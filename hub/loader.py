"""Load an adapter folder: a static gate that runs before any adapter code does (A9)."""

import functools
import hashlib
import json
import os
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

import yaml
from jsonschema import Draft202012Validator, SchemaError, ValidationError
from jsonschema.exceptions import best_match  # pyright: ignore[reportUnknownVariableType]

# A wheel carries spec/, adapters/, playbooks/ and views/ in hub/_bundled/; a checkout has them beside
# hub/ (ADR 0019). Resolved, so the built-in origin check compares real paths.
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
    """The folder is not a loadable adapter; the message says why."""


@dataclass(frozen=True)
class Adapter:
    folder: Path
    manifest: dict[str, Any]
    content_hash: str
    # Run-type schemas by manifest path, parsed from the hashed bytes, never re-read from disk.
    schemas: dict[str, dict[str, Any]]
    # `built-in` only from the hub's own adapters/ folder, so any other folder gets the mod
    # stamp (ADR 0009, ADR 0013).
    origin: str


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
        raise LoadError("the adapter folder is a link; symlinks are not allowed")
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


def _parse_manifest(files: dict[str, bytes]) -> dict[str, Any]:
    if "adapter.yaml" not in files:
        raise LoadError("adapter.yaml: not found")
    try:
        manifest = yaml.load(files["adapter.yaml"].decode("utf-8"), Loader=_NoAliasLoader)
    except (yaml.YAMLError, ValueError, RecursionError) as exc:
        raise LoadError(f"adapter.yaml: {exc}") from exc
    error = schema_error(spec_schema("adapter"), manifest)
    if error is not None:
        raise LoadError(f"adapter.yaml: {error}")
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


def load_adapter(folder: Path) -> Adapter:
    """Validate the manifest and its schemas and hash the folder, without running adapter code.

    The hash and the checks use the same bytes, so the hash describes exactly what was checked.
    """
    try:
        files = read_folder(folder)
        digest = hash_files(files)
    except (OSError, ValueError) as exc:
        raise LoadError(f"cannot read the adapter folder: {exc}") from exc
    manifest = _parse_manifest(files)
    schemas = {
        run_type[key]: _check_schema(files, run_type[key])
        for run_type in manifest["run_types"]
        for key in ("input_schema", "result_schema")
    }
    return Adapter(folder, manifest, digest, schemas, _origin(folder))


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


def record_pass(adapter: Adapter, data_root: Path, record: dict[str, str]) -> Path:
    """Record that `gta check` passed this content hash, and return where (ADR 0017)."""
    path = _pass(data_root, adapter.content_hash)
    write_whole(path, json.dumps(record, indent=2) + "\n")
    return path


def unchanged(adapter: Adapter) -> bool:
    """Whether the folder still holds the bytes it was loaded and hashed from."""
    try:
        return content_hash(adapter.folder) == adapter.content_hash
    except (OSError, ValueError, LoadError):
        return False


def refusal(adapter: Adapter, checks: Path | None) -> str | None:
    """Why the hub must not run this adapter now, or None: the one admission rule (ADR 0017).

    A built-in always runs. A mod needs the bytes it was loaded from and a pass recorded in
    `checks` for their hash; `checks` is None only while `gta check` runs the mod under test.
    """
    if adapter.origin == "built-in":
        return None
    if not unchanged(adapter):
        return "the mod changed since it was loaded; run `gta check` on it"
    if checks is not None and not _pass(checks, adapter.content_hash).is_file():
        return f'no conformance pass for this content; run `gta check "{adapter.folder}"`'
    return None


def discover_parts(
    data_root: Path, built_in: Path = BUILT_IN
) -> tuple[dict[str, Adapter], list[dict[str, str]]]:
    """The built-ins, then the mods in `<data root>/mods/` (ADR 0017)."""
    return discover(built_in, data_root / "mods", checks=data_root)


def discover(
    *folders: Path, checks: Path | None = None
) -> tuple[dict[str, Adapter], list[dict[str, str]]]:
    """Every adapter folder under each of `folders` that exists, in order: the ones that load,
    and stubs saying why not. The first folder found keeps a name. With `checks`, a mod needs
    a pass recorded there for its current content hash, so an unchecked one takes no name."""
    adapters: dict[str, Adapter] = {}
    stubs: list[dict[str, str]] = []
    subs: list[Path] = []
    for folder in (f for f in folders if f.is_dir()):
        try:
            subs += sorted(p for p in folder.iterdir() if p.name not in SKIPPED)
        except OSError as exc:
            stubs.append({"name": folder.name, "origin": _origin(folder), "reason": str(exc)})
    for sub in (p for p in subs if p.is_dir()):
        try:
            adapter = load_adapter(sub)
        except LoadError as exc:
            stubs.append({"name": sub.name, "origin": _origin(sub), "reason": str(exc)})
            continue
        name = adapter.manifest["name"]
        reason = refusal(adapter, checks) if checks is not None else None
        if reason is None and name in adapters:  # a later folder never replaces a found part
            reason = f"{adapters[name].folder.name} already provides the adapter {name}"
        if reason is None:
            adapters[name] = adapter
            continue
        stubs.append({"name": sub.name, "origin": adapter.origin, "reason": reason})
    return adapters, stubs
