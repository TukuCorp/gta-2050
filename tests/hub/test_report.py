"""The offline report built from the spec's example records: golden output and the mod stamp."""

import hashlib
import importlib.util
import json
from pathlib import Path
from typing import Any, cast

import pytest

from hub import evidence, report, runs
from hub.report import render_report
from hub.runner import RunError

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "spec" / "examples"
GOLDEN = ROOT / "tests" / "golden" / "report" / "pysam.report.html"
REOPT = "run_08914cb7e18e955541382545b0cbc35e"
PYSAM = "run_407023b728ca63f88e766d47121f93da"
MOD = "run_a7d6f03d526834f2d32d99531a6634af"
TITLE = "What PPA price gives the owner an 8 % IRR?"
ANSWER = "About 9.7 US cents per kWh, on the synthetic 1 MW system REopt sized."


def seed(data_root: Path, record: dict[str, Any]) -> None:
    folder = runs.folder(record["evidence_id"], data_root)
    folder.mkdir(parents=True)
    runs.write_record(folder, record)


def example(name: str) -> dict[str, Any]:
    return json.loads((EXAMPLES / f"{name}.evidence.json").read_text(encoding="utf-8"))


@pytest.fixture
def data_root(tmp_path: Path) -> Path:
    for name in ("reopt-api", "pysam", "pysam-mod"):
        seed(tmp_path, example(name))
    return tmp_path


def stamp(html: str) -> str:
    return html.split('<section id="mods">', 1)[1].split("</section>", 1)[0]


def test_the_report_matches_the_golden_file(data_root: Path) -> None:
    path = render_report([PYSAM], TITLE, ANSWER, data_root)

    html = path.read_text(encoding="utf-8")

    assert path.parent == data_root / "reports"
    # The golden file holds `{version}`, so a version bump does not change it.
    assert html.replace(evidence.version(), "{version}") == GOLDEN.read_text(encoding="utf-8")
    # What the golden file must show: the whole lineage, and no stamp for built-in runs.
    assert PYSAM in html and REOPT in html and MOD not in html
    assert "No mods" in stamp(html)


def test_a_mod_run_is_stamped_with_its_content_hash(data_root: Path) -> None:
    mod = example("pysam-mod")["activity"]["adapter"]

    html = render_report([MOD], TITLE, ANSWER, data_root).read_text(encoding="utf-8")

    assert mod["name"] in stamp(html)
    assert mod["content_hash"] in stamp(html)


def test_a_mod_run_deep_in_the_lineage_is_still_stamped(data_root: Path) -> None:
    """ADR 0009: a mod anywhere in the lineage, not only the requested run, is stamped."""
    child = example("pysam")
    child_id = "run_" + "c" * 32
    child["evidence_id"] = child["activity"]["run_id"] = child_id
    child["wasDerivedFrom"] = [MOD]
    seed(data_root, child)
    mod = example("pysam-mod")["activity"]["adapter"]

    html = render_report([child_id], TITLE, ANSWER, data_root).read_text(encoding="utf-8")

    assert mod["content_hash"] in stamp(html)
    assert MOD in stamp(html)


def test_each_report_gets_its_own_file(data_root: Path) -> None:
    first = render_report([PYSAM], TITLE, ANSWER, data_root)
    second = render_report([PYSAM], TITLE, ANSWER, data_root)

    assert first != second
    assert first.name.startswith("report_") and first.suffix == ".html"


def test_an_unknown_run_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="there is no run"):
        render_report([PYSAM], TITLE, ANSWER, tmp_path)
    assert not (tmp_path / "reports").exists()


def test_at_least_one_run_is_needed(data_root: Path) -> None:
    with pytest.raises(ValueError, match="at least one run"):
        render_report([], TITLE, ANSWER, data_root)


# The Process Run Crate beside each report (ADR 0016).
CRATE_GOLDEN = ROOT / "tests" / "golden" / "report" / "pysam.crate.json"
PROFILE = "https://w3id.org/ro/wfrun/process/0.6"


def crate_text(report: Path) -> str:
    return (report.with_suffix(".crate") / "ro-crate-metadata.json").read_text(encoding="utf-8")


def graph(report: Path) -> dict[str, dict[str, Any]]:
    return {e["@id"]: e for e in json.loads(crate_text(report))["@graph"]}


def ids(value: Any) -> list[str]:
    values = cast(list[Any], value) if isinstance(value, list) else [value]
    return [v["@id"] for v in values]


def test_the_crate_matches_the_golden_file(data_root: Path) -> None:
    report = render_report([PYSAM], TITLE, ANSWER, data_root)

    found = graph(report)
    page = found[f"#reports/{report.name}"]
    assert page["sha256"] == hashlib.sha256(report.read_bytes()).hexdigest()
    shown = (
        crate_text(report)
        .replace(report.stem, "{report}")
        .replace(found["./"]["datePublished"], "{date}")
        .replace(page["sha256"], "{report_sha256}")
        .replace(evidence.version(), "{version}")
    )
    # The golden file holds these placeholders for what changes between renders and versions.
    assert shown == CRATE_GOLDEN.read_text(encoding="utf-8")


def test_every_run_and_file_in_the_lineage_is_in_the_crate(data_root: Path) -> None:
    found = graph(render_report([PYSAM], TITLE, ANSWER, data_root))

    for name in ("pysam", "reopt-api"):
        record = example(name)
        run_id, raw = record["evidence_id"], record["entity"]["raw_result"]
        action = found[f"#{run_id}"]
        for used in record["used"]:
            assert f"#{used['path']}" in ids(action["object"])
            assert found[f"#{used['path']}"]["sha256"] == used["sha256"]
        raw_id = f"#{runs.path(run_id, raw['path'])}"
        assert raw_id in ids(action["result"]) and found[raw_id]["sha256"] == raw["sha256"]
        assert action["subjectOf"] == {"@id": f"#{runs.path(run_id, runs.RECORD)}"}
        engine = found[action["instrument"]["@id"]]
        assert engine["name"] == record["activity"]["engine"]["name"]
        assert engine["softwareVersion"] == record["activity"]["engine"]["version"]
    assert f"#{MOD}" not in found


def test_the_crate_has_the_profiles_required_properties(data_root: Path) -> None:
    report = render_report([PYSAM], TITLE, ANSWER, data_root)
    document, found = json.loads(crate_text(report)), graph(report)

    assert document["@context"][0] == "https://w3id.org/ro/crate/1.3/context"
    descriptor = found["ro-crate-metadata.json"]
    assert descriptor["@type"] == "CreativeWork" and descriptor["about"] == {"@id": "./"}
    assert descriptor["conformsTo"] == {"@id": "https://w3id.org/ro/crate/1.3"}
    root = found["./"]
    assert root["@type"] == "Dataset"
    assert {"name", "description", "datePublished", "license"} <= root.keys()
    assert PROFILE in ids(root["conformsTo"]) and PROFILE in found
    actions = [e for e in found.values() if e["@type"] == "CreateAction"]
    assert sorted(ids(root["mentions"])) == sorted(a["@id"] for a in actions)
    for action in actions:
        assert found[action["instrument"]["@id"]]["@type"] == "SoftwareApplication"
        assert {"name", "endTime", "actionStatus"} <= action.keys()
    # Every local reference names an entity in the crate.
    for entity in found.values():
        for value in entity.values():
            refs = cast(list[Any], value) if isinstance(value, list) else [value]
            local: list[str] = [r["@id"] for r in refs if isinstance(r, dict) and "@id" in r]
            assert {i for i in local if not i.startswith("http")} <= found.keys(), entity


def test_records_that_disagree_on_a_files_hash_get_no_report(data_root: Path) -> None:
    child = example("pysam")
    child_id = "run_" + "d" * 32
    child["evidence_id"] = child["activity"]["run_id"] = child_id
    child["used"][0]["sha256"] = "0" * 64
    seed(data_root, child)

    with pytest.raises(ValueError, match="two different sha256"):
        render_report([child_id], TITLE, ANSWER, data_root)
    assert not (data_root / "reports").exists()


def test_the_crate_strips_hidden_characters_like_the_page(data_root: Path) -> None:
    """T14: a failed run's error and an input's licence are engine or user text."""
    child = example("pysam")
    child_id = "run_" + "e" * 32
    child["evidence_id"] = child["activity"]["run_id"] = child_id
    child["entity"] = {}
    child["activity"] |= {"status": "failed", "error": "bad‮input​"}
    child["used"][1]["licence"] = "CC0⁦-1.0"
    seed(data_root, child)

    text = crate_text(render_report([child_id], "Q‍?", ANSWER, data_root))

    assert not {"‮", "​", "⁦", "‍"} & set(text)
    assert '"error": "badinput"' in text and '"license": "CC0-1.0"' in text


def test_a_mod_run_says_so_in_the_crate(data_root: Path) -> None:
    mod = example("pysam-mod")["activity"]["adapter"]

    action = graph(render_report([MOD], TITLE, ANSWER, data_root))[f"#{MOD}"]

    assert "mod" in action["description"] and mod["content_hash"] in action["description"]


VIEW = ROOT / "views" / "report" / "view.py"


@pytest.mark.parametrize(
    ("script", "shown"),
    [
        ("print('[]')", "the report view failed"),
        ("import sys; sys.exit('the view broke')", "the view broke"),
        ('print(\'{"style": ""}\')', "the report view failed"),
    ],
)
def test_a_broken_view_fails_the_report_without_writing_it(
    data_root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, script: str, shown: str
) -> None:
    broken = tmp_path / "view.py"
    broken.write_text(script, encoding="utf-8")
    monkeypatch.setattr(report, "VIEW", broken)

    with pytest.raises(RunError, match=shown):
        render_report([PYSAM], TITLE, ANSWER, data_root)

    assert not (data_root / "reports").exists()


def test_the_view_strips_and_escapes_text_as_the_hub_does() -> None:
    spec = importlib.util.spec_from_file_location("report_view", VIEW)
    assert spec is not None and spec.loader is not None
    view = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(view)
    corpus = [
        "<b>&",
        "a\u202eb\u200bc\u2066d\u200de\u00ad",
        "x\ufe0fy\u034fz\U000e0041",
        "t\tn\nr\r",
    ]

    assert [view.text(s) for s in corpus] == [report.text(s) for s in corpus]
