"""Build and validate the .mcpb bundle archive from mcpb/manifest.json."""

import json
import re
import sys
import tomllib
import zipfile
from pathlib import Path
from typing import Any, cast

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = ROOT / "mcpb" / "manifest.json"
DEFAULT_PYPROJECT = ROOT / "pyproject.toml"


def _pep440_to_semver(version: str) -> str:
    match = re.fullmatch(r"(\d+\.\d+\.\d+)a(\d+)", version)
    if match:
        return f"{match.group(1)}-alpha.{match.group(2)}"
    return version


def build_mcpb(
    out_dir: Path,
    manifest_path: Path = DEFAULT_MANIFEST,
    pyproject_path: Path = DEFAULT_PYPROJECT,
) -> Path:
    """Validate manifest.json against pyproject.toml and write `<name>-<version>.mcpb`."""
    raw = manifest_path.read_text(encoding="utf-8")
    doc: Any = json.loads(raw)
    if not isinstance(doc, dict):
        raise ValueError(f"{manifest_path}: manifest must be a JSON object")
    manifest = cast(dict[str, Any], doc)
    name = manifest.get("name")
    version = manifest.get("version")
    if not isinstance(name, str) or not name.strip():
        raise ValueError(f"{manifest_path}: missing name")
    if not isinstance(version, str) or not version.strip():
        raise ValueError(f"{manifest_path}: missing version")

    pyproject = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
    project = cast(dict[str, Any], pyproject["project"])
    expected_version = _pep440_to_semver(str(project["version"]))
    if version != expected_version:
        raise ValueError(
            f"{manifest_path}: version {version!r} does not match "
            f"pyproject.toml {expected_version!r}"
        )

    out_dir.mkdir(parents=True, exist_ok=True)
    bundle = out_dir / f"{name}-{version}.mcpb"
    with zipfile.ZipFile(bundle, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("manifest.json", raw)
    return bundle


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    out_dir = Path(args[0]) if args else ROOT / "dist"
    bundle = build_mcpb(out_dir)
    print(bundle)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
