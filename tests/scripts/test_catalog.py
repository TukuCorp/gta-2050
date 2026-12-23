"""scripts/catalog.py on a small list and real local git repositories (ADR 0030)."""

import csv
import datetime
import subprocess
from pathlib import Path

import pytest
import yaml

from scripts import catalog
from scripts.catalog import Facts, Tool, facts, licence, listed, rows, score

TODAY = datetime.date(2026, 12, 22)
ROOT = Path(__file__).resolve().parents[2]
FULL = {"interface": 2, "synthetic_data": 2, "flagship_fit": 1, "runtime_cost": 1}
MIT = """MIT License

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction"""
LIST = """## Energy Systems
> text
### Grid Analysis and Planning
- [GridTool](https://github.com/example/GridTool) - Plans [grids](https://example.org).
- [Unsafe](ext::sh) - Not a web link.
## Consumption
### Buildings and Heating
- [House](https://gitlab.com/example/house.git) - Heats.
### Agriculture and Nutrition
- [Farm](https://github.com/example/farm) - Out of scope.
"""


def commit(repo: Path, date: str, email: str, files: dict[str, str]) -> None:
    for name, text in files.items():
        (repo / name).write_text(text, encoding="utf-8")
    who = ["-c", f"user.email={email}", "-c", "user.name=x", "-c", "commit.gpgsign=false"]
    env = {"GIT_AUTHOR_DATE": f"{date}T00:00:00Z", "GIT_COMMITTER_DATE": f"{date}T00:00:00Z"}
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(
        ["git", "-C", str(repo), *who, "commit", "-q", "--no-verify", "-m", date],
        check=True,
        env=catalog.os.environ | env,
    )


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    path = tmp_path / "repo"
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    commit(path, "2020-01-01", "old@example.org", {"LICENSE": MIT, "a": "1"})
    return path


def test_the_list_keeps_only_transition_categories_and_web_links() -> None:
    assert listed(LIST) == [
        Tool(
            "GridTool",
            "https://github.com/example/GridTool",
            "Energy Systems / Grid Analysis and Planning",
        ),
        Tool(
            "House", "https://gitlab.com/example/house.git", "Consumption / Buildings and Heating"
        ),
    ]


def test_a_live_repository_gives_its_authors_last_commit_and_licence(repo: Path) -> None:
    commit(repo, "2026-06-01", "one@example.org", {"a": "2"})
    commit(repo, "2026-07-01", "Two@example.org", {"a": "3"})
    commit(repo, "2026-08-01", "two@example.org", {"a": "4"})
    commit(repo, "2026-09-01", "bump[bot]@users.noreply.github.com", {"a": "5"})

    assert facts(repo.as_uri(), TODAY) == Facts("MIT", "2026-09-01", 2)


def test_a_dormant_repository_still_gives_its_last_commit_and_licence(repo: Path) -> None:
    assert facts(repo.as_uri(), TODAY) == Facts("MIT", "2020-01-01", 0)


@pytest.mark.parametrize(("failures", "authors"), [(1, 2), (9, None)])
def test_a_clone_that_fails_never_undercounts_a_live_repository(
    repo: Path, monkeypatch: pytest.MonkeyPatch, failures: int, authors: int | None
) -> None:
    """A dropped connection is not dormancy: the one-commit clone would show one author."""
    commit(repo, "2026-06-01", "one@example.org", {"a": "2"})
    commit(repo, "2026-07-01", "two@example.org", {"a": "3"})
    left, git = [failures], catalog._git  # pyright: ignore[reportPrivateUsage]

    def flaky(*args: str) -> str:
        if any(arg.startswith("--shallow-since") for arg in args) and left[0]:
            left[0] -= 1
            raise subprocess.TimeoutExpired("git", 1)
        return git(*args)

    monkeypatch.setattr(catalog, "_git", flaky)
    assert facts(repo.as_uri(), TODAY).authors == authors


def test_a_repository_that_cannot_be_cloned_gives_nothing(tmp_path: Path) -> None:
    assert facts((tmp_path / "missing").as_uri(), TODAY) == Facts()


@pytest.mark.parametrize(
    ("texts", "spdx"),
    [
        ([MIT], "MIT"),
        (["Apache License\n  Version 2.0, January 2004"], "Apache-2.0"),
        (["GNU GENERAL PUBLIC LICENSE\n Version 3, 29 June 2007\n GNU Affero"], "GPL-3.0"),
        (
            [
                "GNU GENERAL PUBLIC LICENSE\nVersion 3",
                "GNU LESSER GENERAL PUBLIC LICENSE\nVersion 3",
            ],
            "LGPL-3.0",
        ),
        (["Redistribution and use in source and binary forms, with"], "BSD-2-Clause"),
        (
            ["Redistribution and use in source and binary forms ... endorse or promote"],
            "BSD-3-Clause",
        ),
        ([MIT, "Apache License Version 2.0"], "review"),  # a person decides between two
        (["YEAR: 2024\nCOPYRIGHT HOLDER: x", MIT], "MIT"),  # an R package's pair of files
        (["GNU General Public License\n=====\n\n_Version 3, 29 June 2007_"], "GPL-3.0"),
        (["Attribution 4.0 International\n====="], "CC-BY-4.0"),
        (["Attribution-NonCommercial 4.0 International"], "review"),
        (["Apache License\nVersion 2.0", MIT], "review"),
        (["Apache License\nVersion 2.0\n\nParts are under the MIT License:\n" + MIT], "review"),
        (["All rights reserved."], "review"),
        ([MIT.replace("without restriction", "for NON-COMMERCIAL purposes only")], "review"),
        ([], "review"),
    ],
)
def test_licence_files_give_one_spdx_id_or_ask_for_review(texts: list[str], spdx: str) -> None:
    assert licence(texts) == spdx


@pytest.mark.parametrize(
    ("found", "total"),
    [
        (Facts("MIT", "2026-09-01", 3), 10),
        (Facts("GPL-3.0", "2026-09-01", 2), 8),
        (Facts("MIT", "2025-01-01", 0), 8),
        (Facts("review", "2026-09-01", 3), None),
        (Facts(), None),
    ],
)
def test_the_score_is_the_rubric_total_or_unknown(found: Facts, total: int | None) -> None:
    assert score(FULL, found, TODAY) == total
    assert score({}, found, TODAY) is None


def test_a_scored_tool_gets_one_row_whether_or_not_the_list_has_it() -> None:
    tools = [Tool("Listed", "https://github.com/a/LISTED", "Energy Systems")]
    judged = [
        {"name": "Listed", "url": "https://github.com/a/listed"},
        {"name": "Seed", "url": "https://github.com/c/seed"},
    ]
    found = {"https://github.com/a/listed": Facts("MIT", "2026-09-01", 3)}  # by repository

    table = rows(tools, [e | {"category": "Emissions"} | FULL for e in judged], found, TODAY)

    assert sorted(row["url"] for row in table) == [
        "https://github.com/a/listed",
        "https://github.com/c/seed",
    ]
    assert {row["status"] for row in table} == {"listed"}
    assert {row["name"]: row["score"] for row in table} == {"Listed": 10, "Seed": None}


@pytest.fixture
def small_catalog(repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A catalog folder whose outside list is a local repository with two commits."""
    commit(repo, "2026-06-01", "one@example.org", {"README.md": LIST})
    folder = tmp_path / "catalog"
    folder.mkdir()
    (folder / "list-commit.txt").write_text(head(repo) + "\n", encoding="utf-8")
    (folder / "catalog.csv").write_text("name\nGridTool\nHouse\n", encoding="utf-8")
    judged = {"name": "GridTool", "url": "https://github.com/example/GridTool"}
    entry = judged | {"category": "Energy Systems"} | FULL
    (folder / "scores.yaml").write_text(yaml.safe_dump([entry]), encoding="utf-8")
    added = "- [New](https://github.com/example/new) - Just listed.\n"
    grown = LIST.replace("## Consumption\n", added + "## Consumption\n")
    commit(repo, "2026-07-01", "one@example.org", {"README.md": grown})
    monkeypatch.setattr(catalog, "LIST_REPO", repo.as_uri())
    monkeypatch.setattr(catalog, "CATALOG", folder / "catalog.csv")
    monkeypatch.setattr(catalog, "SCORES", folder / "scores.yaml")
    monkeypatch.setattr(catalog, "LIST_COMMIT", folder / "list-commit.txt")
    monkeypatch.setattr(catalog, "facts", healthy)
    return folder


def healthy(url: str, today: datetime.date) -> Facts:
    return Facts("MIT", today.isoformat(), 3)


def unreadable(url: str, today: datetime.date) -> Facts:
    return Facts()


def head(repo: Path) -> str:
    done = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"], check=True, capture_output=True, text=True
    )
    return done.stdout.strip()


def names(folder: Path) -> set[str]:
    with (folder / "catalog.csv").open(encoding="utf-8", newline="") as f:
        return {row["name"] for row in csv.DictReader(f)}


def test_a_rebuild_reads_the_pinned_list_and_latest_moves_the_pin(
    repo: Path, small_catalog: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pin = small_catalog / "list-commit.txt"
    before = pin.read_text("utf-8")

    catalog.main([])
    assert names(small_catalog) == {"GridTool", "House"}
    assert pin.read_text("utf-8") == before

    catalog.main(["--latest"])
    assert names(small_catalog) == {"GridTool", "House", "New"}
    assert pin.read_text("utf-8").strip() == head(repo)
    assert "10 GridTool" in capsys.readouterr().out  # a wrap candidate, for the monthly issue


def test_a_pin_is_never_read_as_a_git_option(small_catalog: Path) -> None:
    (small_catalog / "list-commit.txt").write_text("--upload-pack=git-upload-pack", "utf-8")
    with pytest.raises(subprocess.CalledProcessError):
        catalog.main([])


@pytest.mark.parametrize("failure", ["unread", "shrunk"])
def test_a_rebuild_that_lost_its_sources_writes_nothing(
    small_catalog: Path, monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    if failure == "unread":
        monkeypatch.setattr(catalog, "facts", unreadable)
    else:
        table = small_catalog / "catalog.csv"
        table.write_text("name\n" + "x\n" * 9, encoding="utf-8")
    before = {path: path.read_bytes() for path in small_catalog.iterdir()}

    with pytest.raises(SystemExit, match="not written"):
        catalog.main(["--latest"])

    assert {path: path.read_bytes() for path in small_catalog.iterdir()} == before


def test_the_committed_catalog_agrees_with_the_built_in_adapters() -> None:
    with catalog.CATALOG.open(encoding="utf-8", newline="") as f:
        table = list(csv.DictReader(f))

    shown = {row["adapter"]: row["status"] for row in table if row["adapter"]}
    assert shown == dict(catalog.built_in().values())
    assert {row["status"] for row in table if not row["adapter"]} == {"listed"}
    keys = [catalog.key(row["url"]) for row in table]
    assert len(keys) == len(set(keys))
    assert not [row for row in table if "@" in "".join(row.values())], "a personal email"
