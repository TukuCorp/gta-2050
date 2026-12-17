"""Tests for CITATION.cff and .zenodo.json metadata completeness and consistency."""

import json
import tomllib
from pathlib import Path
from typing import Any, cast

import yaml

ROOT = Path(__file__).resolve().parents[1]
REPO_URL = "https://github.com/TukuCorp/gta-2050"


def _non_empty_str(mapping: dict[str, Any], key: str) -> str | None:
    value = mapping.get(key)
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def _string_list(mapping: dict[str, Any], key: str) -> list[str] | None:
    value = mapping.get(key)
    if isinstance(value, list) and value:
        items = cast(list[Any], value)
        if all(isinstance(item, str) and item.strip() for item in items):
            return [str(item).strip() for item in items]
    return None


def _person_names(mapping: dict[str, Any], key: str) -> list[str] | None:
    value = mapping.get(key)
    if not isinstance(value, list) or not value:
        return None
    names: list[str] = []
    for entry in cast(list[Any], value):
        if not isinstance(entry, dict):
            return None
        entry_map = cast(dict[str, Any], entry)
        name = _non_empty_str(entry_map, "name")
        if name is None:
            family = _non_empty_str(entry_map, "family-names")
            given = _non_empty_str(entry_map, "given-names")
            name = f"{given} {family}".strip() if family and given else family
        if not name:
            return None
        names.append(name)
    return names


def citation_problems(root: Path) -> list[str]:
    problems: list[str] = []
    raw_cff: Any = yaml.safe_load((root / "CITATION.cff").read_text(encoding="utf-8"))
    raw_zenodo: Any = json.loads((root / ".zenodo.json").read_text(encoding="utf-8"))
    pyproject = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    project = cast(dict[str, Any], pyproject["project"])

    if not isinstance(raw_cff, dict):
        return ["CITATION.cff must be a YAML mapping"]
    if not isinstance(raw_zenodo, dict):
        return [".zenodo.json must be a JSON object"]

    cff = cast(dict[str, Any], raw_cff)
    zenodo = cast(dict[str, Any], raw_zenodo)

    if _non_empty_str(cff, "cff-version") != "1.2.0":
        problems.append("CITATION.cff: cff-version must be '1.2.0'")
    if _non_empty_str(cff, "type") != "software":
        problems.append("CITATION.cff: type must be 'software'")
    if _non_empty_str(cff, "message") is None:
        problems.append("CITATION.cff: missing message")
    if _non_empty_str(cff, "repository-code") != REPO_URL:
        problems.append(f"CITATION.cff: repository-code must be {REPO_URL!r}")

    cff_title = _non_empty_str(cff, "title")
    cff_license = _non_empty_str(cff, "license")
    cff_abstract = _non_empty_str(cff, "abstract")
    cff_keywords = _string_list(cff, "keywords")
    cff_authors = _person_names(cff, "authors")
    for label, val in (
        ("title", cff_title),
        ("license", cff_license),
        ("abstract", cff_abstract),
        ("keywords", cff_keywords),
        ("authors", cff_authors),
    ):
        if val is None:
            problems.append(f"CITATION.cff: missing or empty {label}")

    if _non_empty_str(zenodo, "upload_type") != "software":
        problems.append(".zenodo.json: upload_type must be 'software'")
    zen_title = _non_empty_str(zenodo, "title")
    zen_license = _non_empty_str(zenodo, "license")
    zen_desc = _non_empty_str(zenodo, "description")
    zen_keywords = _string_list(zenodo, "keywords")
    zen_creators = _person_names(zenodo, "creators")
    for label, val in (
        ("title", zen_title),
        ("license", zen_license),
        ("description", zen_desc),
        ("keywords", zen_keywords),
        ("creators", zen_creators),
    ):
        if val is None:
            problems.append(f".zenodo.json: missing or empty {label}")

    if cff_title and zen_title and cff_title != zen_title:
        problems.append("title mismatch between CITATION.cff and .zenodo.json")
    py_license = _non_empty_str(project, "license")
    if py_license is None:
        problems.append("pyproject.toml: missing or empty license")
    if cff_license and zen_license and cff_license != zen_license:
        problems.append("license mismatch between CITATION.cff and .zenodo.json")
    if py_license and cff_license and cff_license != py_license:
        problems.append("license mismatch between CITATION.cff and pyproject.toml")
    if cff_abstract and zen_desc and cff_abstract != zen_desc:
        problems.append("abstract/description mismatch between CITATION.cff and .zenodo.json")
    if cff_keywords and zen_keywords and cff_keywords != zen_keywords:
        problems.append("keywords mismatch between CITATION.cff and .zenodo.json")
    if cff_authors and zen_creators and cff_authors != zen_creators:
        problems.append("authors/creators mismatch between CITATION.cff and .zenodo.json")

    cff_version = cff.get("version")
    py_version = _non_empty_str(project, "version")
    if cff_version is not None and py_version and str(cff_version) != py_version:
        problems.append("version mismatch between CITATION.cff and pyproject.toml")

    return problems


def test_repo_citation_and_zenodo_metadata_are_valid_and_consistent() -> None:
    assert citation_problems(ROOT) == []


def test_citation_problems_catches_mismatches_and_missing_fields(tmp_path: Path) -> None:
    for name in ("CITATION.cff", ".zenodo.json", "pyproject.toml"):
        (tmp_path / name).write_text((ROOT / name).read_text(encoding="utf-8"), encoding="utf-8")
    assert citation_problems(tmp_path) == []

    (tmp_path / ".zenodo.json").write_text(
        '{"title": "wrong", "upload_type": "dataset", "description": "other", '
        '"creators": [{"name": "Someone Else"}], "license": "Apache-2.0", "keywords": ["x"]}\n',
        encoding="utf-8",
    )
    problems = citation_problems(tmp_path)
    joined = "\n".join(problems)
    assert "upload_type" in joined
    assert "title" in joined
    assert "license" in joined
    assert "description" in joined
    assert "keywords" in joined
    assert "creators" in joined


def test_citation_problems_catches_missing_fields_and_missing_pyproject_license(
    tmp_path: Path,
) -> None:
    for name in ("CITATION.cff", ".zenodo.json", "pyproject.toml"):
        (tmp_path / name).write_text((ROOT / name).read_text(encoding="utf-8"), encoding="utf-8")

    cff = (tmp_path / "CITATION.cff").read_text(encoding="utf-8")
    (tmp_path / "CITATION.cff").write_text(
        "\n".join(line for line in cff.splitlines() if not line.startswith("abstract:")) + "\n",
        encoding="utf-8",
    )
    zenodo: dict[str, Any] = json.loads((tmp_path / ".zenodo.json").read_text(encoding="utf-8"))
    zenodo.pop("keywords", None)
    (tmp_path / ".zenodo.json").write_text(json.dumps(zenodo), encoding="utf-8")
    pyproject = (tmp_path / "pyproject.toml").read_text(encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text(
        "\n".join(line for line in pyproject.splitlines() if not line.startswith("license ="))
        + "\n",
        encoding="utf-8",
    )

    joined = "\n".join(citation_problems(tmp_path))
    assert "CITATION.cff: missing or empty abstract" in joined
    assert ".zenodo.json: missing or empty keywords" in joined
    assert "pyproject.toml: missing or empty license" in joined
