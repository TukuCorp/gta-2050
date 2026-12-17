"""Tests for the PyPI Trusted Publishing workflow and ADR 0024."""

import re
from pathlib import Path
from typing import Any, cast

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "publish.yml"
ADR = ROOT / "docs" / "adr" / "0024-pypi-trusted-publishing.md"
SHA_REF_RE = re.compile(r"^[^@\s]+@[0-9a-f]{40}$")


def test_publish_workflow_is_dispatch_only_oidc_and_sha_pinned() -> None:
    assert WORKFLOW.is_file(), "missing .github/workflows/publish.yml"
    text = WORKFLOW.read_text(encoding="utf-8")
    doc: Any = yaml.safe_load(text)
    assert isinstance(doc, dict)
    workflow = cast(dict[Any, Any], doc)

    # PyYAML 1.1 parses bare `on:` as boolean True.
    triggers: Any = workflow.get("on", workflow.get(True))
    assert isinstance(triggers, dict)
    assert set(cast(dict[str, Any], triggers).keys()) == {"workflow_dispatch"}

    assert "id-token" not in cast(dict[str, Any], workflow.get("permissions", {}))
    jobs = cast(dict[str, Any], workflow["jobs"])
    for job_name, job_obj in jobs.items():
        if job_name != "publish":
            job_perms = cast(dict[str, Any], cast(dict[str, Any], job_obj).get("permissions", {}))
            assert "id-token" not in job_perms
    publish_job = cast(dict[str, Any], jobs["publish"])
    env_spec: Any = publish_job.get("environment")
    env_name: Any = (
        cast(dict[str, Any], env_spec).get("name") if isinstance(env_spec, dict) else env_spec
    )
    assert env_name == "pypi"
    perms = cast(dict[str, Any], publish_job["permissions"])
    assert perms.get("id-token") == "write"

    uses_refs: list[str] = []
    publish_uses: list[str] = []
    for job_name, job in jobs.items():
        for step in cast(list[dict[str, Any]], cast(dict[str, Any], job).get("steps", [])):
            if "uses" in step:
                ref = str(step["uses"])
                uses_refs.append(ref)
                if job_name == "publish":
                    publish_uses.append(ref)
                else:
                    assert not ref.startswith("pypa/gh-action-pypi-publish@")

    assert uses_refs
    for ref in uses_refs:
        assert SHA_REF_RE.fullmatch(ref), f"unpinned action ref: {ref!r}"
    assert any(ref.startswith("pypa/gh-action-pypi-publish@") for ref in publish_uses)
    assert "--require-hashes -r requirements-build.txt" in text
    assert (ROOT / "requirements-build.in").is_file()
    build_lock = ROOT / "requirements-build.txt"
    assert build_lock.is_file() and "--hash=sha256:" in build_lock.read_text(encoding="utf-8")
    for forbidden in ("PYPI_API_TOKEN", "TWINE_PASSWORD", "TWINE_USERNAME"):
        assert forbidden not in text


def test_pypi_trusted_publishing_adr_exists() -> None:
    assert ADR.is_file(), f"missing {ADR.relative_to(ROOT)}"
