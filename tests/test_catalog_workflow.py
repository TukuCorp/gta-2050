"""The monthly catalog job: the job that reads outside repositories can write nothing (ADR 0032)."""

import re
from pathlib import Path
from typing import Any

import yaml

WORKFLOW = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "catalog.yml"
PINNED = re.compile(r"[^@\s]+@[0-9a-f]{40}")


def test_only_the_job_that_reads_no_outside_repository_can_write() -> None:
    workflow: dict[Any, Any] = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))

    assert set(workflow[True]) == {"schedule", "workflow_dispatch"}  # YAML 1.1 reads `on` as True
    assert workflow["permissions"] == {"contents": "read"}
    assert set(workflow["jobs"]) == {"rebuild", "propose"}
    rebuild, propose = workflow["jobs"]["rebuild"], workflow["jobs"]["propose"]
    assert "permissions" not in rebuild
    checkouts = [s for s in rebuild["steps"] if s.get("uses", "").startswith("actions/checkout@")]
    assert [step["with"] for step in checkouts] == [{"persist-credentials": False}]
    assert propose["permissions"] == {"contents": "write", "issues": "write"}
    assert "scripts/catalog.py --latest" in str(rebuild["steps"])
    assert "python" not in str(propose["steps"])
    assert "```" not in str(propose["steps"])  # outside text could close a fence; indent it
    refs = [step["uses"] for job in (rebuild, propose) for step in job["steps"] if "uses" in step]
    assert refs and all(PINNED.fullmatch(ref) for ref in refs)
