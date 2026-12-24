"""Recorded playbook runs under docs/examples/ stay true: valid Evidence, and the report's lineage
is the runs the transcript started (#66)."""

import json
import re
from pathlib import Path

import pytest

from hub.loader import PLAYBOOKS, SPEC, schema_error, spec_schema

# Recorded runs, by an agent or a script; docs/examples/mods/ holds example mods instead (#87).
EXAMPLES = sorted(
    p for p in (SPEC.parent / "docs" / "examples").glob("*") if p.is_dir() and p.name != "mods"
)
RUN_ID = re.compile(r"run_[0-9a-f]{32}")
# Claude Code prefixes the server's name; the scripted client does not (#4).
# A fixed chain's status lists the runs it started (ADR 0035).
STARTED = re.compile(r"### Call `(?:mcp__gta__)?(?:start_run|get_run_status)`")


def test_every_playbook_has_a_recorded_run() -> None:
    assert {p.name for p in EXAMPLES} == {p.stem for p in PLAYBOOKS.glob("*.md")}


@pytest.mark.parametrize("example", EXAMPLES, ids=lambda p: p.name)
def test_the_examples_evidence_validates(example: Path) -> None:
    records = sorted((example / "data" / "runs").glob("*/evidence.json"))

    assert records, f"{example.name} has no Evidence"
    for path in records:
        evidence = json.loads(path.read_text(encoding="utf-8"))
        assert schema_error(spec_schema("evidence"), evidence) is None, path
        assert evidence["evidence_id"] == path.parent.name


@pytest.mark.parametrize("example", EXAMPLES, ids=lambda p: p.name)
def test_the_reports_lineage_is_the_runs_the_transcript_started(example: Path) -> None:
    transcript = (example / "transcript.md").read_text(encoding="utf-8")
    run_ids: set[str] = set()
    assert re.search(r"### Call `(?:mcp__gta__)?(?:start_run|run_playbook)`", transcript)
    for call in STARTED.split(transcript)[1:]:
        started = RUN_ID.findall(call.split("### Result", 1)[1].split("### ", 1)[0])
        assert started, call
        run_ids |= set(started)
    assert run_ids, f"{example.name}'s transcript starts no runs"
    (crate,) = (example / "data" / "reports").glob("*.crate/ro-crate-metadata.json")

    graph = json.loads(crate.read_text(encoding="utf-8"))["@graph"]
    actions = {e["@id"].removeprefix("#") for e in graph if e["@type"] == "CreateAction"}

    assert actions == run_ids
    derived: set[str] = set()
    for run_id in run_ids:
        record = example / "data" / "runs" / run_id / "evidence.json"
        derived |= set(json.loads(record.read_text(encoding="utf-8"))["wasDerivedFrom"])
    if len(run_ids) == 1:  # a one-run playbook (grid) has no lineage to show
        assert not derived, f"{example.name}'s only run claims lineage"
    else:
        assert derived, f"{example.name} shows no lineage between its runs"
    assert derived <= run_ids
