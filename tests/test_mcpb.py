"""Tests for the .mcpb bundle manifest and local build script."""

import json
import re
import tomllib
import zipfile
from pathlib import Path
from typing import Any, cast

import pytest

from scripts.build_mcpb import build_mcpb

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "mcpb" / "manifest.json"


def _pep440_to_semver(version: str) -> str:
    match = re.fullmatch(r"(\d+\.\d+\.\d+)a(\d+)", version)
    if match:
        return f"{match.group(1)}-alpha.{match.group(2)}"
    return version


def test_mcpb_manifest_declares_uvx_gta_2050_serve_and_matches_pyproject() -> None:
    assert MANIFEST.is_file(), "missing mcpb/manifest.json"
    doc: dict[str, Any] = json.loads(MANIFEST.read_text(encoding="utf-8"))
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    project = cast(dict[str, Any], pyproject["project"])

    assert doc["manifest_version"] == "0.3"
    assert doc["name"] == project["name"]
    assert doc["version"] == _pep440_to_semver(str(project["version"]))
    assert doc["license"] == project["license"]
    assert isinstance(doc["author"], dict) and doc["author"]["name"] == "The gta Authors"

    server = cast(dict[str, Any], doc["server"])
    mcp_config = cast(dict[str, Any], server["mcp_config"])
    assert mcp_config["command"] == "uvx"
    args = cast(list[str], mcp_config["args"])
    scripts = cast(dict[str, Any], project["scripts"])
    assert "gta" in scripts
    assert args[:4] == ["--from", project["name"], "gta", "serve"]

    user_config = cast(dict[str, Any], doc["user_config"])
    api_key = cast(dict[str, Any], user_config["nlr_developer_api_key"])
    assert api_key["sensitive"] is True
    assert api_key["required"] is False


def test_build_mcpb_packs_clean_archive_without_bundling_hub(tmp_path: Path) -> None:
    bundle = build_mcpb(tmp_path)

    assert bundle.is_file() and bundle.suffix == ".mcpb"
    with zipfile.ZipFile(bundle) as archive:
        names = archive.namelist()
        assert names == ["manifest.json"]
        packed = json.loads(archive.read("manifest.json").decode("utf-8"))
        assert packed["name"] == "gta-2050"


def test_build_mcpb_rejects_version_mismatch(tmp_path: Path) -> None:
    bad: dict[str, Any] = json.loads(MANIFEST.read_text(encoding="utf-8"))
    bad["version"] = "9.9.9"
    bad_manifest = tmp_path / "manifest.json"
    bad_manifest.write_text(json.dumps(bad), encoding="utf-8")

    with pytest.raises(ValueError, match="version"):
        build_mcpb(tmp_path / "out", manifest_path=bad_manifest)
