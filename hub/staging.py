"""Stage a run's file inputs: confine them, copy them read-only, record their hashes (T2)."""

import copy
import hashlib
import mimetypes
import os
import re
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from hub import runs
from hub.loader import is_link, schema_error
from hub.runs import InputError, read_file

# File names must fit the Evidence `used[].path` pattern, which also rejects device names.
NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*")
DEVICE = re.compile(r"(con|prn|aux|nul|com[0-9]|lpt[0-9])(\..*)?", re.IGNORECASE)
# A file from an earlier run, named by run id and file name (spec/README.md).
RUN_FILE = re.compile(f"({runs.RUN_ID.pattern})/({NAME.pattern})")
# The built-in table only: the module-level one also reads the Windows registry, which maps
# .csv differently from machine to machine.
MEDIA_TYPES = mimetypes.MimeTypes()


@dataclass(frozen=True)
class Staged:
    inputs: dict[str, Any]
    used: list[dict[str, str]]
    derived_from: list[str]


def _user_file(field: str, value: str, inputs_folder: Path) -> Path:
    if value.startswith(("\\\\", "//")):
        raise InputError(f"{field}: UNC and device paths are not allowed")
    root = inputs_folder.resolve(strict=True)
    path = Path(os.path.normpath(root / value))
    if not path.is_relative_to(root) or path == root:
        raise InputError(f"{field}: {value} is outside the inputs folder")
    if not NAME.fullmatch(path.name) or DEVICE.fullmatch(path.name):
        raise InputError(f"{field}: rename {path.name} to letters, digits, '.', '_' and '-' only")
    # Checking each folder for a link or junction, rather than comparing the resolved path,
    # keeps 8.3 names and subst drives working. read_file checks the file itself.
    for parent in path.parents:
        if parent == root:
            break
        try:
            linked = is_link(parent)
        except OSError as exc:
            raise InputError(f"{field}: {value} not found in the inputs folder") from exc
        if linked:
            raise InputError(f"{field}: {value} goes through a link, which is not allowed")
    return path


def _stage_copy(data: bytes, digest: str, name: str, data_root: Path) -> Path:
    """Content-addressed, so a changed file never overwrites a copy an earlier run used."""
    target = data_root / "inputs" / digest / name
    if target.exists():
        return target
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        # A unique name, so a copy an interrupted run left behind never blocks this one.
        fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=f".{name}.", suffix=".partial")
        partial = Path(tmp)
        try:
            with os.fdopen(fd, "wb") as file:
                file.write(data)
            partial.replace(target)
            # Linux containers run as the invoking user; elsewhere `nobody` has to read it.
            target.chmod(0o400 if sys.platform == "linux" else 0o444)
        finally:
            partial.unlink(missing_ok=True)
    except OSError as exc:
        raise InputError(f"cannot stage {name}: {exc}") from exc
    return target


def with_defaults(schema: dict[str, Any], inputs: dict[str, Any]) -> dict[str, Any]:
    """The inputs with each missing top-level field set to a copy of its schema default."""
    properties: dict[str, Any] = schema.get("properties", {})
    defaults = {k: spec["default"] for k, spec in properties.items() if "default" in spec}
    return copy.deepcopy(defaults) | inputs


def stage_inputs(
    schema: dict[str, Any], inputs: dict[str, Any], data_root: Path, inputs_folder: Path
) -> Staged:
    """Validate the inputs, fill schema defaults, and replace each top-level `gta-file` value
    with a path to read, so the staged inputs are exactly what the adapter runs with."""
    staged = with_defaults(schema, inputs)
    error = schema_error(schema, staged)
    if error is not None:
        raise InputError(f"inputs: {error}")
    used: list[dict[str, str]] = []
    derived_from: list[str] = []
    for field, spec in schema.get("properties", {}).items():
        if field not in staged or spec.get("format") != "gta-file":
            continue
        value: str = staged[field]
        match = RUN_FILE.fullmatch(value)
        if match:
            run_id, name = match.groups()
            data = runs.raw_result(field, run_id, name, data_root)
            derived_from.append(run_id)
        else:
            source = _user_file(field, value, inputs_folder)
            name = source.name
            data = read_file(field, source)
        digest = hashlib.sha256(data).hexdigest()
        # The adapter always reads a read-only copy of the bytes just hashed, never the source.
        copy = _stage_copy(data, digest, name, data_root)
        rel = runs.path(match[1], name) if match else f"inputs/{digest}/{name}"
        staged[field] = str(copy)
        media_type = MEDIA_TYPES.guess_type(name)[0] or "application/octet-stream"
        used.append({"role": field, "sha256": digest, "media_type": media_type, "path": rel})
    return Staged(inputs=staged, used=used, derived_from=derived_from)
