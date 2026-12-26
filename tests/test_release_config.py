"""Tests for M6 release-please configuration, workflow, and ADR 0023."""

import json
import re
import tomllib
from pathlib import Path
from typing import Any, cast

import yaml

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "release-please-config.json"
MANIFEST = ROOT / ".release-please-manifest.json"
WORKFLOW = ROOT / ".github" / "workflows" / "release-please.yml"
ADR = ROOT / "docs" / "adr" / "0023-release-please-for-versioning-and-changelog.md"
SHA_REF_RE = re.compile(r"^[^@\s]+@[0-9a-f]{40}$")


def _pep440_to_semver(version: str) -> str:
    match = re.fullmatch(r"(\d+\.\d+\.\d+)a(\d+)", version)
    if match:
        return f"{match.group(1)}-alpha.{match.group(2)}"
    return version


def test_release_please_config_and_manifest_match_pyproject() -> None:
    assert CONFIG.is_file(), "missing release-please-config.json"
    assert MANIFEST.is_file(), "missing .release-please-manifest.json"

    config: dict[str, Any] = json.loads(CONFIG.read_text(encoding="utf-8"))
    manifest: dict[str, Any] = json.loads(MANIFEST.read_text(encoding="utf-8"))
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    project_name: str = pyproject["project"]["name"]
    project_version: str = pyproject["project"]["version"]

    root_pkg: dict[str, Any] = config["packages"]["."]
    assert root_pkg["release-type"] == "python"
    assert root_pkg["package-name"] == project_name
    # The bundle's version moves with the package; CITATION.cff stays versionless until launch.
    bundle = {"type": "json", "path": "mcpb/manifest.json", "jsonpath": "$.version"}
    assert root_pkg["extra-files"] == [bundle]
    assert manifest["."] == _pep440_to_semver(project_version)


def test_release_please_workflow_is_dispatch_only_and_sha_pinned() -> None:
    assert WORKFLOW.is_file(), "missing .github/workflows/release-please.yml"
    text = WORKFLOW.read_text(encoding="utf-8")
    doc: Any = yaml.safe_load(text)
    assert isinstance(doc, dict)
    workflow = cast(dict[Any, Any], doc)

    # PyYAML 1.1 parses bare `on:` as boolean True.
    triggers: Any = workflow.get("on", workflow.get(True))
    assert isinstance(triggers, dict)
    trigger_keys = set(cast(dict[str, Any], triggers).keys())
    assert trigger_keys == {"workflow_dispatch"}
    assert workflow.get("permissions") == {"contents": "write", "pull-requests": "write"}

    jobs = cast(dict[str, Any], workflow["jobs"])
    uses_refs: list[str] = []
    for job in jobs.values():
        job_map = cast(dict[str, Any], job)
        for step in cast(list[dict[str, Any]], job_map.get("steps", [])):
            if "uses" in step:
                uses_refs.append(str(step["uses"]))

    assert uses_refs, "expected at least one action step"
    for ref in uses_refs:
        assert SHA_REF_RE.fullmatch(ref), f"unpinned action ref: {ref!r}"
    assert any(ref.startswith("googleapis/release-please-action@") for ref in uses_refs)
    for forbidden in ("pypi-publish", "twine", "uv publish"):
        assert forbidden not in text


def test_release_please_adr_exists() -> None:
    assert ADR.is_file(), f"missing {ADR.relative_to(ROOT)}"
