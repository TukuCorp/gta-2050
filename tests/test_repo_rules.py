import re
import subprocess
import tomllib
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
MAX_LINES = 1000


def test_python_files_stay_under_the_line_cap() -> None:
    listed = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "*.py"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()

    too_long = [
        name
        for name in listed
        if (ROOT / name).exists()
        and len((ROOT / name).read_text(encoding="utf-8").splitlines()) > MAX_LINES
    ]

    assert too_long == []


ADR_DIR = ROOT / "docs" / "adr"
ADR_SECTIONS = ("## Status", "## Context", "## Decision", "## Consequences")


def test_adr_folder_explains_when_to_write_one() -> None:
    readme = (ADR_DIR / "README.md").read_text(encoding="utf-8")

    assert "0000-template.md" in readme
    assert "dependency" in readme.lower()


def test_every_adr_has_the_required_sections() -> None:
    adrs = sorted(ADR_DIR.glob("[0-9][0-9][0-9][0-9]-*.md"))

    missing = {
        adr.name: [s for s in ADR_SECTIONS if s not in adr.read_text(encoding="utf-8")]
        for adr in adrs
    }

    assert ADR_DIR / "0000-template.md" in adrs
    assert {name: gaps for name, gaps in missing.items() if gaps} == {}


COMMUNITY_FILES = (
    "AI_POLICY.md",
    "CITATION.cff",
    "CODE_OF_CONDUCT.md",
    "CONTRIBUTING.md",
    "GOVERNANCE.md",
    "SECURITY.md",
    "SUPPORT.md",
    "THIRD_PARTY_NOTICES.md",
    ".zenodo.json",
    ".github/CODEOWNERS",
    ".github/pull_request_template.md",
    ".github/ISSUE_TEMPLATE/bug.yml",
    ".github/ISSUE_TEMPLATE/feature.yml",
    ".github/ISSUE_TEMPLATE/wrap-request.yml",
)


def test_community_files_required_before_going_public_exist() -> None:
    assert [name for name in COMMUNITY_FILES if not (ROOT / name).is_file()] == []


# A bare `input.json` name, not an example such as `examples/<run_type>.input.json`.
RUN_LAYOUT = re.compile(r"""["']runs[/"']|evidence\.json|["'/]input\.json""")
PASS_FOLDER = re.compile(r"""(/|\(|,)\s*["']checks[/"'](?!\s*:)""")


def test_only_the_run_store_knows_the_run_folder_layout() -> None:
    offenders = [
        f"{path.name}:{number}"
        for path in sorted((ROOT / "hub").rglob("*.py"))
        if path.name != "runs.py"
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if RUN_LAYOUT.search(line)
    ]

    assert offenders == [], f"use hub.runs for run folders and Evidence files: {offenders}"


def test_only_the_loader_knows_where_passes_live() -> None:
    offenders = [
        f"{path.name}:{number}"
        for path in sorted((ROOT / "hub").rglob("*.py"))
        if path.name != "loader.py"
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if PASS_FOLDER.search(line)  # `report["checks"]` is doctor's output, not a path
    ]

    assert offenders == [], (
        f"the pass and the admission rule live in hub/loader.py; call its admission function "
        f"(refusal or record_pass): {offenders}"
    )


def test_no_spec_example_copies_a_real_manifest() -> None:
    copies = [
        path.name
        for path in sorted((ROOT / "spec" / "examples").glob("*.adapter.yaml"))
        if (ROOT / "adapters" / path.name.removesuffix(".adapter.yaml") / "adapter.yaml").is_file()
    ]

    assert copies == [], f"delete these; tests read adapters/<name>/adapter.yaml: {copies}"


def test_adapters_never_read_their_own_schemas() -> None:
    offenders = [
        f"{path.relative_to(ROOT).as_posix()}:{number}"
        for path in sorted((ROOT / "adapters").glob("*/gta_*/**/*.py"))
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if "schemas" in line
    ]

    assert offenders == [], f"the hub stages input.json with schema defaults filled: {offenders}"


GOLDEN_DIR = ROOT / "tests" / "golden"
TABLE_ROW = re.compile(r"^\|(?P<files>[^|]*`[^|]*)\|(?P<source>[^|]*)\|(?P<licence>[^|]*)\|\s*$")
BANNED_SOURCE = re.compile(
    r"(?<![a-z])(abcd|ngfs|iea)(?![a-z])|international energy agency|network for greening",
    re.IGNORECASE,
)
OPEN_LICENCE = re.compile(r"(CC0-1\.0|CC-BY-4\.0|public domain)( \([^)]*\))?", re.IGNORECASE)


def fixture_problems(golden: Path) -> list[str]:
    problems = [
        f"{path.name}: outside a case folder" for path in golden.iterdir() if path.is_file()
    ]
    for folder in sorted(path for path in golden.iterdir() if path.is_dir()):
        readme = folder / "README.md"
        text = readme.read_text(encoding="utf-8") if readme.is_file() else ""
        rows = [match for line in text.splitlines() if (match := TABLE_ROW.match(line))]
        listed = {name for row in rows for name in re.findall(r"`([^`]+)`", row["files"])}
        listed.add("README.md")
        files = (
            path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file()
        )
        problems += [
            f"{folder.name}/{name}: no source and licence row"
            for name in sorted(files)
            if name not in listed
        ]
        for row in rows:
            named = row["files"].strip()
            if BANNED_SOURCE.search(row.group(0)):
                problems.append(f"{folder.name}: {named} names ABCD, NGFS or IEA (DEC-021)")
            if not OPEN_LICENCE.fullmatch(row["licence"].strip()):
                problems.append(f"{folder.name}: {named} is not CC0, CC-BY or public domain")
    return problems


def test_every_fixture_records_an_open_source_and_licence() -> None:
    problems = fixture_problems(GOLDEN_DIR)

    assert problems == [], f"CON-001: list each fixture in its folder's README.md table: {problems}"


def test_the_fixture_rule_catches_hidden_sources_and_files(tmp_path: Path) -> None:
    case = tmp_path / "case"
    (case / "data").mkdir(parents=True)
    (tmp_path / "stray.csv").write_text("x")
    (case / "data" / "deep.csv").write_text("x")
    for name in ("a.csv", "b.csv", "c.csv", "d.csv"):
        (case / name).write_text("x")
    (case / "README.md").write_text(
        "| `a.csv` | IEA_WEO table | CC0-1.0 |\n"
        "| `b.csv` | International Energy Agency | CC0-1.0 |\n"
        "| `c.csv` | gta generated | CC0-1.0 but proprietary |\n"
        "| `d.csv` | gta generated | CC0-1.0 (derived from ngfs) |\n"
        "| `data` | gta generated | CC0-1.0 |\n",
        encoding="utf-8",
    )

    problems = fixture_problems(tmp_path)

    assert problems == [
        "stray.csv: outside a case folder",
        "case/data/deep.csv: no source and licence row",
        "case: `a.csv` names ABCD, NGFS or IEA (DEC-021)",
        "case: `b.csv` names ABCD, NGFS or IEA (DEC-021)",
        "case: `c.csv` is not CC0, CC-BY or public domain",
        "case: `d.csv` names ABCD, NGFS or IEA (DEC-021)",
    ]


# The v0.4 hub budget (ADR 0034); only an ADR raises it (STRATEGY.md, ADR 0028).
HUB_BUDGET = 2200


def test_the_hub_stays_within_its_line_budget() -> None:
    lines = sum(
        len(f.read_text(encoding="utf-8").splitlines()) for f in (ROOT / "hub").glob("*.py")
    )

    assert lines <= HUB_BUDGET


PYTHON_RUNTIMES = {"python", "hosted-api"}
PYTHONPATH_VALUE = re.compile(r"""PYTHONPATH\s*[:=]\s*["']?([^"'\s`]+)""")
DEPTRY_LINE = re.compile(
    r"^\s*\(cd adapters/([a-z0-9-]+)\s+&&\s+\S*deptry \."
    r" --requirements-files requirements\.in --known-first-party ([A-Za-z0-9_]+)(?=\s|\)).*\)\s*$"
)


def _python_adapters() -> dict[str, str]:
    adapters: dict[str, str] = {}
    for path in sorted((ROOT / "adapters").glob("*/adapter.yaml")):
        manifest: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
        if manifest["runtime"]["kind"] in PYTHON_RUNTIMES:
            adapters[path.parent.name] = manifest["command"][2]
    return adapters


def _missing_from_shell_lists(rel_path: str, adapters: dict[str, str]) -> list[str]:
    lines = [
        line
        for line in (ROOT / rel_path).read_text(encoding="utf-8").splitlines()
        if not line.lstrip().startswith("#")
    ]
    pythonpath = {
        entry
        for line in lines
        if (match := PYTHONPATH_VALUE.search(line))
        for entry in re.split(r"[:;]", match.group(1))
    }
    deptry_pairs = {
        (match.group(1), match.group(2)) for line in lines if (match := DEPTRY_LINE.match(line))
    }
    missing = [
        f"{rel_path} PYTHONPATH: {name}"
        for name in adapters
        if f"adapters/{name}" not in pythonpath
    ]
    missing += [
        f"{rel_path} deptry lines: {name}"
        for name, pkg in adapters.items()
        if (name, pkg) not in deptry_pairs
    ]
    return missing


def test_every_python_adapter_is_listed_in_the_import_and_deptry_checks() -> None:
    adapters = _python_adapters()
    assert adapters

    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    importlinter: dict[str, Any] = pyproject["tool"]["importlinter"]
    contracts: dict[str, dict[str, Any]] = {c["name"]: c for c in importlinter["contracts"]}
    pyproject_lists: list[tuple[str, list[str]]] = [
        ("root_packages", importlinter["root_packages"]),
        (
            "forbidden_modules (the hub never imports an adapter)",
            contracts["the hub never imports an adapter"]["forbidden_modules"],
        ),
        (
            "modules (adapters never import each other)",
            contracts["adapters never import each other"]["modules"],
        ),
    ]

    missing = [
        f"pyproject.toml {label}: {name} ({pkg})"
        for label, entries in pyproject_lists
        for name, pkg in adapters.items()
        if pkg not in entries
    ]
    for rel_path in (".github/workflows/ci.yml", "CLAUDE.md"):
        missing += _missing_from_shell_lists(rel_path, adapters)

    assert missing == [], f"register every Python adapter in every lint list: {missing}"
