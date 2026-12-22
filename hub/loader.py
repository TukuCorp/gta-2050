"""Load a part's folder: a static gate that runs before any of its code does (A9)."""

import functools
import hashlib
import json
import os
import stat
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypeVar, cast

import yaml
from jsonschema import Draft202012Validator, SchemaError, ValidationError
from jsonschema.exceptions import best_match  # pyright: ignore[reportUnknownVariableType]

# A wheel carries spec/, adapters/, playbooks/ and views/ in hub/_bundled/; a checkout has them
# beside hub/ (ADR 0019). Resolved, so the built-in origin check compares real paths.
_BUNDLED = Path(__file__).resolve().parent / "_bundled"
_HOME = _BUNDLED if _BUNDLED.is_dir() else _BUNDLED.parent.parent
SPEC = _HOME / "spec"
BUILT_IN = _HOME / "adapters"
PLAYBOOKS = _HOME / "playbooks"
VIEWS = _HOME / "views"
SKIPPED = {"__pycache__", ".git"}
# O_NOFOLLOW closes the gap between the link check and the open; O_NONBLOCK stops a FIFO
# from hanging the open. Neither exists on Windows, where the reparse-point check covers links.
OPEN_FLAGS = (
    os.O_RDONLY
    | getattr(os, "O_NOFOLLOW", 0)
    | getattr(os, "O_NONBLOCK", 0)
    | getattr(os, "O_BINARY", 0)
)


class LoadError(Exception):
    """The folder is not a loadable part; the message says why."""


@dataclass(frozen=True)
class Part:
    folder: Path
    manifest: dict[str, Any]
    content_hash: str
    # `built-in` only from the hub's own adapters/ folder, so any other folder gets the mod
    # stamp (ADR 0009, ADR 0013).
    origin: str


@dataclass(frozen=True)
class Adapter(Part):
    # Run-type schemas by manifest path, parsed from the hashed bytes, never re-read from disk.
    schemas: dict[str, dict[str, Any]]


@dataclass(frozen=True)
class View(Part):
    """A report view mod (ADR 0031). The built-in view is part of the hub's own report."""


PartT = TypeVar("PartT", bound=Part)


class _NoAliasLoader(yaml.SafeLoader):
    """Safe YAML without anchors and aliases, which can expand exponentially."""

    def compose_node(self, parent: Any, index: Any) -> Any:
        if self.check_event(yaml.AliasEvent):
            raise yaml.YAMLError("aliases are not allowed")
        return super().compose_node(parent, index)  # pyright: ignore[reportUnknownMemberType]


def is_link(path: Path) -> bool:
    info = path.lstat()
    reparse = getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    return stat.S_ISLNK(info.st_mode) or bool(reparse)


def read_regular(path: Path, rel: str) -> bytes:
    fd = os.open(path, OPEN_FLAGS)
    with os.fdopen(fd, "rb") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            raise LoadError(f"{rel}: not a regular file")
        return f.read()


def read_folder(folder: Path) -> dict[str, bytes]:
    """Every hashed file's bytes by relative POSIX path, read once; links fail the load."""
    if is_link(folder):  # origin and hash must describe the installed folder itself
        raise LoadError("the folder is a link; symlinks are not allowed")
    files: dict[str, bytes] = {}

    def fail(exc: OSError) -> None:
        raise exc

    for root, dirs, names in os.walk(folder, onerror=fail):  # an unreadable folder fails the load
        for name in dirs + names:
            path = Path(root, name)
            if is_link(path):
                raise LoadError(f"{path.relative_to(folder).as_posix()}: symlinks are not allowed")
        dirs[:] = [d for d in dirs if d not in SKIPPED]
        for name in names:
            path = Path(root, name)
            rel = path.relative_to(folder).as_posix()
            files[rel] = read_regular(path, rel)
    return files


def hash_files(files: dict[str, bytes]) -> str:
    """SHA-256 of the folder listing defined in spec/README.md, byte-exact."""
    lines = [
        rel.encode() + b"\0" + hashlib.sha256(data).hexdigest().encode() + b"\n"
        for rel, data in files.items()
    ]
    return hashlib.sha256(b"".join(sorted(lines))).hexdigest()


def content_hash(folder: Path) -> str:
    return hash_files(read_folder(folder))


def _parse_manifest(files: dict[str, bytes], kind: str) -> dict[str, Any]:
    name = f"{kind}.yaml"
    if name not in files:
        raise LoadError(f"{name}: not found")
    if {"adapter.yaml", "view.yaml"} <= files.keys():  # a pass is for a hash, not a kind (T10)
        raise LoadError("a folder holds one part: adapter.yaml or view.yaml, not both")
    try:
        manifest = yaml.load(files[name].decode("utf-8"), Loader=_NoAliasLoader)
    except (yaml.YAMLError, ValueError, RecursionError) as exc:
        raise LoadError(f"{name}: {exc}") from exc
    error = schema_error(spec_schema(kind), manifest)
    if error is not None:
        raise LoadError(f"{name}: {error}")
    return cast(dict[str, Any], manifest)


@functools.cache
def spec_schema(name: str) -> dict[str, Any]:
    return json.loads((SPEC / f"{name}.schema.json").read_text(encoding="utf-8"))


def schema_error(schema: dict[str, Any], doc: Any) -> str | None:
    """The most relevant validation error as `<json path>: <message>`, or None if valid."""
    errors: list[ValidationError] = list(
        Draft202012Validator(schema).iter_errors(doc)  # pyright: ignore[reportUnknownMemberType]
    )
    # jsonschema's error type is only partly typed; Any keeps strict mode quiet on its attributes.
    error = cast(Any, best_match(errors))
    if error is None:
        return None
    where = "/".join(str(part) for part in error.absolute_path) or "(root)"
    return f"{where}: {error.message}"


def _count_file_inputs(node: Any) -> int:
    if isinstance(node, list):
        return sum(_count_file_inputs(item) for item in cast(list[Any], node))
    if not isinstance(node, dict):
        return 0
    node = cast(dict[str, Any], node)
    here = 1 if node.get("format") == "gta-file" else 0
    return here + sum(_count_file_inputs(value) for value in node.values())


def _check_schema(files: dict[str, bytes], rel: str) -> dict[str, Any]:
    if rel not in files:
        raise LoadError(f"{rel}: not found among the hashed files")
    try:
        schema = json.loads(files[rel])
        Draft202012Validator.check_schema(schema)
    except (ValueError, RecursionError, SchemaError) as exc:
        raise LoadError(f"{rel}: not a valid JSON Schema: {exc}") from exc
    if not isinstance(schema, dict):
        raise LoadError(f"{rel}: schema must be a JSON object")
    schema = cast(dict[str, Any], schema)
    props = schema.get("properties", {})
    if any(not isinstance(p, dict) for p in props.values()):
        raise LoadError(f"{rel}: each property schema must be a JSON object")
    # The hub stages only these, so a file input anywhere else would reach the adapter unconfined.
    top = [p for p in props.values() if p.get("format") == "gta-file"]
    if any(p.get("type") != "string" for p in top) or _count_file_inputs(schema) != len(top):
        raise LoadError(f"{rel}: gta-file is allowed only on a top-level property of type string")
    return schema


def _read_part(folder: Path, kind: str) -> tuple[dict[str, bytes], str, dict[str, Any]]:
    """The files, content hash and manifest, without running the part's code.

    The hash and the checks use the same bytes, so the hash describes exactly what was checked.
    """
    try:
        files = read_folder(folder)
        digest = hash_files(files)
    except (OSError, ValueError) as exc:
        raise LoadError(f"cannot read the folder: {exc}") from exc
    return files, digest, _parse_manifest(files, kind)


def load_adapter(folder: Path) -> Adapter:
    files, digest, manifest = _read_part(folder, "adapter")
    schemas = {
        run_type[key]: _check_schema(files, run_type[key])
        for run_type in manifest["run_types"]
        for key in ("input_schema", "result_schema")
    }
    return Adapter(folder, manifest, digest, _origin(folder), schemas)


def load_view(folder: Path) -> View:
    files, digest, manifest = _read_part(folder, "view")
    if "view.py" not in files:
        raise LoadError("view.py: not found")
    return View(folder, manifest, digest, "mod")


def is_view(folder: Path) -> bool:
    return os.path.isfile(folder / "view.yaml")  # false, not an error, if it cannot be searched


def _origin(folder: Path) -> str:
    return "built-in" if folder.resolve().is_relative_to(BUILT_IN) else "mod"


def write_whole(path: Path, content: str) -> None:
    """Written whole, then renamed, so a failed write never leaves a file that looks complete."""
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(".partial")
    partial.write_text(content, encoding="utf-8", newline="\n")
    partial.replace(path)


def _pass(data_root: Path, digest: str) -> Path:
    return data_root / "checks" / f"{digest}.json"


def record_pass(part: Part, data_root: Path, record: dict[str, str]) -> Path:
    """Record that `gta check` passed this content hash, and return where (ADR 0017)."""
    path = _pass(data_root, part.content_hash)
    write_whole(path, json.dumps(record, indent=2) + "\n")
    return path


def unchanged(part: Part) -> bool:
    """Whether the folder still holds the bytes it was loaded and hashed from."""
    try:
        return content_hash(part.folder) == part.content_hash
    except (OSError, ValueError, LoadError):
        return False


def refusal(part: Part, checks: Path | None) -> str | None:
    """Why the hub must not run this part now, or None: the one admission rule (ADR 0017).

    A built-in always runs. A mod needs the bytes it was loaded from and a pass recorded in
    `checks` for their hash; `checks` is None only while `gta check` runs the mod under test.
    """
    if part.origin == "built-in":
        return None
    if not unchanged(part):
        return "the mod changed since it was loaded; run `gta check` on it"
    if checks is not None and not _pass(checks, part.content_hash).is_file():
        return f'no conformance pass for this content; run `gta check "{part.folder}"`'
    return None


def discover_parts(
    data_root: Path, built_in: Path = BUILT_IN
) -> tuple[dict[str, Adapter], list[dict[str, str]]]:
    """The built-ins, then the mods in `<data root>/mods/` (ADR 0017)."""
    return discover(built_in, data_root / "mods", checks=data_root)


def discover_views(data_root: Path) -> tuple[dict[str, View], list[dict[str, str]]]:
    """The report view mods in `<data root>/mods/` (ADR 0031)."""
    return _discover((data_root / "mods",), data_root, load_view, "report-view")


def discover(
    *folders: Path, checks: Path | None = None
) -> tuple[dict[str, Adapter], list[dict[str, str]]]:
    """Every adapter folder under each of `folders` that exists, in order: the ones that load,
    and stubs saying why not. The first folder found keeps a name. With `checks`, a mod needs
    a pass recorded there for its current content hash, so an unchecked one takes no name."""
    return _discover(folders, checks, load_adapter, "adapter")


def _stub(folder: Path, kind: str, reason: str) -> dict[str, str]:
    return {"name": folder.name, "kind": kind, "origin": _origin(folder), "reason": reason}


def _discover(
    folders: tuple[Path, ...], checks: Path | None, load: Callable[[Path], PartT], kind: str
) -> tuple[dict[str, PartT], list[dict[str, str]]]:
    parts: dict[str, PartT] = {}
    stubs: list[dict[str, str]] = []
    subs: list[Path] = []
    for folder in (f for f in folders if f.is_dir()):
        try:
            subs += sorted(p for p in folder.iterdir() if p.name not in SKIPPED)
        except OSError as exc:
            if kind == "adapter":  # both kinds list mods/, so one of them reports it
                stubs.append(_stub(folder, kind, str(exc)))
    for sub in (p for p in subs if p.is_dir() and is_view(p) == (kind == "report-view")):
        try:
            part = load(sub)
        except LoadError as exc:
            stubs.append(_stub(sub, kind, str(exc)))
            continue
        name = part.manifest["name"]
        reason = refusal(part, checks) if checks is not None else None
        if reason is None and name in parts:  # a later folder never replaces a found part
            reason = f"{parts[name].folder.name} already provides the {kind} {name}"
        if reason is None:
            parts[name] = part
            continue
        stubs.append(_stub(sub, kind, reason))
    return parts, stubs
