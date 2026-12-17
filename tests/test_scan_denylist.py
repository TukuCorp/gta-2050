import os
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "scan_denylist.py"
TERM = "Zephyrcorp"


def scan(*files: Path, cwd: Path, denylist: Path | None = None) -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if k != "GTA_DENYLIST"}
    if denylist is not None:
        env["GTA_DENYLIST"] = str(denylist)
    return subprocess.run(
        [sys.executable, str(SCRIPT), *map(str, files)],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
    )


def git(*args: str, cwd: Path) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def write_denylist(path: Path) -> Path:
    path.write_text(f"{TERM}\n", encoding="utf-8")
    return path


def scan_text(
    tmp_path: Path, term: str, content: bytes, list_encoding: str = "utf-8"
) -> subprocess.CompletedProcess[str]:
    denylist = tmp_path / "denylist.txt"
    denylist.write_text(f"{term}\n", encoding=list_encoding)
    target = tmp_path / "note.md"
    target.write_bytes(content)
    return scan(target, cwd=tmp_path, denylist=denylist)


def test_match_fails_and_reports_location_without_the_name(tmp_path: Path) -> None:
    result = scan_text(tmp_path, TERM, f"clean line\nwork for {TERM.upper()} here\n".encode())

    assert result.returncode == 1
    assert "note.md:2" in result.stdout
    assert TERM.lower() not in (result.stdout + result.stderr).lower()


def test_clean_file_passes(tmp_path: Path) -> None:
    assert scan_text(tmp_path, TERM, b"nothing to see\n").returncode == 0


def test_matches_whole_words_only(tmp_path: Path) -> None:
    assert scan_text(tmp_path, TERM, f"pre{TERM}post\n".encode()).returncode == 0


def test_comment_lines_are_not_terms(tmp_path: Path) -> None:
    assert scan_text(tmp_path, f"# Commentco\n{TERM}", b"Commentco is fine\n").returncode == 0


def test_binary_file_is_scanned_without_crashing(tmp_path: Path) -> None:
    content = b"\x00\x80 " + TERM.encode() + b" \x80\n"

    assert scan_text(tmp_path, TERM, content).returncode == 1


def test_missing_denylist_blocks_the_commit(tmp_path: Path) -> None:
    target = tmp_path / "note.md"
    target.write_text("nothing to see\n", encoding="utf-8")

    result = scan(target, cwd=tmp_path, denylist=tmp_path / "absent.txt")

    assert result.returncode == 2
    assert "denylist" in result.stderr.lower()


def test_denylist_saved_with_a_bom_still_matches_its_first_term(tmp_path: Path) -> None:
    assert scan_text(tmp_path, TERM, TERM.encode(), list_encoding="utf-8-sig").returncode == 1


def test_snake_case_form_matches(tmp_path: Path) -> None:
    assert scan_text(tmp_path, TERM, f"{TERM}_loans".encode()).returncode == 1


def test_multi_word_name_matches_when_wrapped_or_hyphenated(tmp_path: Path) -> None:
    wrapped = scan_text(tmp_path, "Blue Harbor", b"one\nBlue\nHarbor")
    hyphenated = scan_text(tmp_path, "Blue Harbor", b"Blue-Harbor")

    assert wrapped.returncode == 1
    assert "note.md:2" in wrapped.stdout
    assert hyphenated.returncode == 1


def test_utf16_file_matches(tmp_path: Path) -> None:
    assert scan_text(tmp_path, TERM, TERM.encode("utf-16")).returncode == 1


def test_cp1252_file_keeps_accented_letters(tmp_path: Path) -> None:
    assert scan_text(tmp_path, "Café", "Café".encode("cp1252")).returncode == 1


def test_decomposed_spelling_matches(tmp_path: Path) -> None:
    assert scan_text(tmp_path, "Café", "Café".encode()).returncode == 1


def test_name_in_a_file_path_fails_without_printing_the_path(tmp_path: Path) -> None:
    denylist = write_denylist(tmp_path / "denylist.txt")
    target = tmp_path / f"{TERM}.md"
    target.write_text(f"{TERM}\n", encoding="utf-8")

    result = scan(target, cwd=tmp_path, denylist=denylist)

    assert result.returncode == 1
    assert TERM.lower() not in (result.stdout + result.stderr).lower()


def test_empty_denylist_passes_with_a_warning(tmp_path: Path) -> None:
    result = scan_text(tmp_path, "# only a comment", TERM.encode())

    assert result.returncode == 0
    assert "no names" in result.stderr.lower()


def test_directory_argument_does_not_crash(tmp_path: Path) -> None:
    denylist = write_denylist(tmp_path / "denylist.txt")
    folder = tmp_path / "submodule"
    folder.mkdir()

    assert scan(folder, cwd=tmp_path, denylist=denylist).returncode == 0


def test_finds_sibling_gta_work_from_repo_and_worktree(tmp_path: Path) -> None:
    (tmp_path / "gta-work").mkdir()
    write_denylist(tmp_path / "gta-work" / "denylist.txt")
    repo = tmp_path / "gta"
    repo.mkdir()
    git("init", "-q", cwd=repo)
    git(
        "-c",
        "user.name=t",
        "-c",
        "user.email=t@example.com",
        "commit",
        "-q",
        "--allow-empty",
        "-m",
        "x",
        cwd=repo,
    )
    worktree = tmp_path / "gta-wt" / "1"
    worktree.parent.mkdir()
    git("worktree", "add", "-q", "-b", "w", str(worktree), cwd=repo)
    target = tmp_path / "note.md"
    target.write_text(f"{TERM}\n", encoding="utf-8")

    assert scan(target, cwd=repo).returncode == 1
    assert scan(target, cwd=worktree).returncode == 1
