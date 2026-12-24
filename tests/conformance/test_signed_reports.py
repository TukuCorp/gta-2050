"""Signed reports (ADR 0034): `gta sign` and `gta verify` on a real run and ssh-keygen."""

import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest
from typer.testing import CliRunner, Result

from hub import crate, runs
from hub.cli import app
from hub.loader import Adapter
from hub.report import render_report
from tests.conformance.echo_runs import result, run_echo


def new_key(path: Path) -> Path:
    argv = ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "throwaway", "-f", str(path)]
    subprocess.run(argv, check=True)
    return path


@pytest.fixture(scope="session")
def key(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return new_key(tmp_path_factory.mktemp("keys") / "id")


@pytest.fixture
def report(echo: Adapter, data_root: Path, inputs_folder: Path, tmp_path: Path) -> Path:
    """A report on one run with a file input, in a data root the test may tamper with."""
    run = run_echo(echo, data_root, inputs_folder, {"text": "x", "file": "profile.csv"})
    assert result(run)
    path = render_report([run.folder.name], "Title", "Answer", data_root)
    root = tmp_path / "root"
    shutil.copytree(run.folder, runs.folder(run.folder.name, root))
    (used,) = (u["path"] for u in run.evidence["used"] if u["path"].startswith("inputs/"))
    shutil.copytree((data_root / used).parent, (root / used).parent)
    shutil.copytree(crate.folder(path), root / "reports" / crate.folder(path).name)
    return Path(shutil.copy(path, root / "reports"))


def gta(*args: str | Path) -> Result:
    return CliRunner().invoke(app, [str(arg) for arg in args])


def sign(report: Path, key: Path) -> None:
    done = gta("sign", report, "--key", key)
    assert done.exit_code == 0, done.output


def public(key: Path) -> Path:
    return key.with_name(f"{key.name}.pub")


def rewrite(path: Path, content: str) -> None:
    path.chmod(0o644)  # staged inputs are read-only
    path.write_text(content, encoding="utf-8")


def test_a_signed_report_verifies_against_its_key(report: Path, key: Path) -> None:
    sign(report, key)

    done = gta("verify", report, "--signer", public(key))

    assert done.exit_code == 0, done.output
    assert f"signed by a key in {public(key).name}" in done.output
    # The page, the run's inputs, record and raw result, and the staged file input.
    assert done.output.count("ok  ") == 5, done.output


@pytest.mark.parametrize(
    "edited",
    [
        "reports/*.html",
        "runs/*/evidence.json",
        "runs/*/input.json",
        "runs/*/raw_result.*",
        "inputs/*/profile.csv",
    ],
)
def test_an_edited_file_fails(report: Path, key: Path, edited: str) -> None:
    sign(report, key)
    root = report.parent.parent
    (path,) = root.glob(edited)
    rewrite(path, path.read_text(encoding="utf-8") + " ")

    for signer in ([], ["--signer", public(key)]):
        done = gta("verify", report, *signer)

        assert done.exit_code == 1
        assert f"CHANGED   {path.relative_to(root).as_posix()}" in done.output
        # The last line is what a reader sees, so it must not be about a sound signature.
        assert done.output.splitlines()[-1].startswith("FAILED: 1 of 5 files changed")
        assert "signed by" not in done.output and "Good" not in done.output


def test_a_forged_crate_fails_even_when_its_hashes_match(report: Path, key: Path) -> None:
    """Someone who edits the page can also correct its hash, but cannot sign the result."""
    sign(report, key)
    metadata = crate.folder(report) / crate.METADATA
    before = runs.read_file("page", report)
    rewrite(report, report.read_text(encoding="utf-8").replace("Answer", "Forged"))
    old, new = (
        hashlib.sha256(data).hexdigest() for data in (before, runs.read_file("page", report))
    )
    rewrite(metadata, metadata.read_text(encoding="utf-8").replace(old, new))

    done = gta("verify", report)

    assert done.exit_code == 1
    assert "CHANGED" not in done.output
    assert "the signature does not match" in done.output


def test_another_key_is_refused(report: Path, key: Path, tmp_path: Path) -> None:
    sign(report, new_key(tmp_path / "other"))

    assert gta("verify", report).exit_code == 0  # a sound signature, by nobody in particular
    done = gta("verify", report, "--signer", public(key))

    assert done.exit_code == 1
    assert "the signature does not match" in done.output


def test_an_unsigned_report_says_so(report: Path, key: Path) -> None:
    done = gta("verify", report)
    assert done.exit_code == 0
    assert "NOT SIGNED" in done.output

    assert gta("verify", report, "--signer", public(key)).exit_code == 1


def test_a_page_sent_without_its_files_says_what_was_not_checked(
    report: Path, key: Path, tmp_path: Path
) -> None:
    sign(report, key)
    sent = tmp_path / "sent" / "reports"
    shutil.copytree(report.parent, sent)

    done = gta("verify", sent / report.name, "--signer", public(key))

    assert done.exit_code == 0, done.output
    assert done.output.count("not here") == 4, done.output
    assert "4 of 5 files could not be checked" in done.output


def test_a_changed_or_incomplete_report_is_not_signed(report: Path, key: Path) -> None:
    root = report.parent.parent
    (record,) = root.glob("runs/*/evidence.json")
    record.unlink()

    done = gta("sign", report, "--key", key)

    assert done.exit_code == 1
    assert not list(crate.folder(report).glob("*.sig"))


def test_signing_again_replaces_the_signature(report: Path, key: Path, tmp_path: Path) -> None:
    sign(report, new_key(tmp_path / "other"))
    sign(report, key)

    assert gta("verify", report, "--signer", public(key)).exit_code == 0


@pytest.mark.parametrize("path", ["../../secret.txt", "//host/share/x", "C:/x", "runs/x/y"])
def test_a_crate_cannot_name_a_file_outside_the_data_root(report: Path, path: str) -> None:
    """A crate comes from someone else, so its paths are checked before any is opened (T2)."""
    metadata = crate.folder(report) / crate.METADATA
    document = json.loads(metadata.read_text(encoding="utf-8"))
    entity = next(e for e in document["@graph"] if e.get("localPath", "").startswith("runs/"))
    entity["localPath"] = path
    rewrite(metadata, json.dumps(document))

    done = gta("verify", report)

    assert done.exit_code == 1
    assert "outside the data root" in done.output


@pytest.mark.parametrize(
    "content", [b"\xff\xfe", b"{", b"[]", b'{"@graph": [{"@id": "./"}]}', b"1" * 5000]
)
def test_a_broken_crate_is_a_plain_error(report: Path, content: bytes) -> None:
    (crate.folder(report) / crate.METADATA).write_bytes(content)

    done = gta("verify", report)

    assert done.exit_code == 1
    assert "is not one gta wrote" in done.output


def test_a_linked_crate_folder_is_refused(report: Path, key: Path, tmp_path: Path) -> None:
    folder = crate.folder(report)
    target = Path(shutil.move(folder, tmp_path / "elsewhere"))
    if os.name == "nt":  # a junction, which any Windows account can make
        subprocess.run(["cmd", "/c", "mklink", "/J", str(folder), str(target)], check=True)
    else:
        folder.symlink_to(target, target_is_directory=True)

    for done in (gta("verify", report), gta("sign", report, "--key", key)):
        assert done.exit_code == 1
        assert "is a link" in done.output
    assert not list(target.glob("*.sig"))


def test_a_private_key_is_not_taken_as_the_signer(report: Path, key: Path) -> None:
    sign(report, key)

    done = gta("verify", report, "--signer", key)

    assert done.exit_code == 1
    assert "holds no SSH public key" in done.output


@pytest.mark.parametrize("encoding", ["utf-8-sig", "utf-16"])
def test_a_key_file_a_windows_editor_saved_is_not_a_mismatch(
    report: Path, key: Path, tmp_path: Path, encoding: str
) -> None:
    sign(report, key)
    saved = tmp_path / "saved.pub"
    saved.write_text(public(key).read_text(encoding="utf-8"), encoding=encoding)

    done = gta("verify", report, "--signer", saved)

    assert (done.exit_code == 0) == (encoding == "utf-8-sig"), done.output
    assert "does not match" not in done.output


@pytest.mark.parametrize("page", [True, False])
def test_a_crate_cannot_print_lines_of_its_own(report: Path, page: bool) -> None:
    metadata = crate.folder(report) / crate.METADATA
    document = json.loads(metadata.read_text(encoding="utf-8"))
    entities = [e for e in document["@graph"] if e["@type"] == "File"]
    fake = "x\nsigned by a key in trusted.pub\r\x1b[2K"
    if page:
        next(e for e in entities if e["encodingFormat"] == "text/html")["localPath"] = fake
    else:
        entity = next(e for e in entities if e["encodingFormat"] != "text/html")
        del entity["localPath"]
        entity["name"] = fake
    rewrite(metadata, json.dumps(document))

    done = gta("verify", report)

    assert not any(line.startswith("signed by") for line in done.output.splitlines())
    assert "\x1b" not in done.output


def test_a_home_path_works_where_the_shell_does_not_expand_it(
    report: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(name, str(report.parent.parent))

    path = f"~/reports/{report.name}"
    assert "error" not in gta("verify", path).output


def test_a_folder_that_cannot_be_written_is_a_plain_error(report: Path, key: Path) -> None:
    (crate.folder(report) / f"{crate.METADATA}.sig").mkdir()

    done = gta("sign", report, "--key", key)

    assert done.exit_code == 1
    assert done.output.startswith("error: ")
