"""Conformance tests for the runner: threat model T1, T2, T3 and T13 (docs/security).

They run the stdlib-only echo fixture adapter for real; it reports how the hub launched it.
"""

import hashlib
import re
import stat
import sys
import time
from pathlib import Path

import pytest

from hub.loader import Adapter
from hub.runs import InputError, new_run_id
from tests.conformance.echo_runs import SECRET, error, result, run_echo, status

ROOT = Path(__file__).resolve().parents[2]
ALLOWED_ENV = {"SYSTEMROOT", "TEMP", "TMP", "PATH", "HOME", "USERPROFILE", "GTA_ECHO_TOKEN"}
# Set by the child's own Python on POSIX when no locale is given (PEP 538), not by the hub.
SET_BY_PYTHON = {"LC_CTYPE"}


def test_no_shell(echo: Adapter, data_root: Path, inputs_folder: Path) -> None:
    hostile = '"; echo pwned > pwned.txt & $(touch pwned) `id` | x'

    run = run_echo(echo, data_root, inputs_folder, {"text": hostile})

    seen = result(run)
    assert seen["inputs"] == {"text": hostile, "greeting": "hello"}
    assert seen["argv"] == [
        "run",
        "--run-type",
        "echo",
        "--input",
        "input.json",
        "--out",
        str(run.folder),
    ]
    assert not list(run.folder.glob("pwned*"))
    hub_source = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "hub").glob("*.py"))
    assert not re.search(r"shell\s*=\s*True|os\.system|os\.popen", hub_source)


def outside_file(tmp_path: Path) -> Path:
    outside = tmp_path / "outside.csv"
    outside.write_text("secret\n", encoding="utf-8")
    return outside


@pytest.mark.parametrize(
    "value",
    [
        "../outside.csv",
        "sub/../../outside.csv",
        "{outside}",
        r"\\server\share\profile.csv",
        "//server/share/profile.csv",
        r"\\.\C:\profile.csv",
        r"\\?\C:\profile.csv",
        "missing.csv",
        "nul",
        f"run_{'0' * 32}/raw_result.json",
        f"run_{'0' * 32}/../input.json",
    ],
)
def test_path_confinement(
    echo: Adapter, data_root: Path, inputs_folder: Path, tmp_path: Path, value: str
) -> None:
    value = value.format(outside=outside_file(tmp_path))
    runs_before = set((data_root / "runs").glob("*"))

    with pytest.raises(InputError):
        run_echo(echo, data_root, inputs_folder, {"file": value})

    assert set((data_root / "runs").glob("*")) == runs_before


def test_path_confinement_rejects_links_out_of_the_inputs_folder(
    echo: Adapter, data_root: Path, inputs_folder: Path, tmp_path: Path
) -> None:
    link = inputs_folder / "link.csv"
    try:
        link.symlink_to(outside_file(tmp_path))
    except OSError:
        pytest.skip("this account cannot create symlinks")

    with pytest.raises(InputError):
        run_echo(echo, data_root, inputs_folder, {"file": "link.csv"})


def test_path_confinement_stages_a_read_only_copy(
    echo: Adapter, data_root: Path, inputs_folder: Path
) -> None:
    data = (inputs_folder / "profile.csv").read_bytes()
    digest = hashlib.sha256(data).hexdigest()

    run = run_echo(echo, data_root, inputs_folder, {"file": "profile.csv"})

    staged = data_root / "inputs" / digest / "profile.csv"
    assert Path(result(run)["inputs"]["file"]) == staged
    assert result(run)["file_text"] == data.decode()
    # Read-only; Linux containers run as the invoking user, elsewhere as nobody.
    mode = stat.S_IMODE(staged.stat().st_mode)
    assert mode == (0o400 if sys.platform == "linux" else 0o444)
    assert run.evidence["used"][1:] == [
        {
            "role": "file",
            "sha256": digest,
            "media_type": "text/csv",
            "path": f"inputs/{digest}/profile.csv",
        }
    ]


def test_path_confinement_passes_an_earlier_run_file_by_id_and_name(
    echo: Adapter, data_root: Path, inputs_folder: Path
) -> None:
    first = run_echo(echo, data_root, inputs_folder, {})

    first_id = first.evidence["evidence_id"]

    second = run_echo(
        echo,
        data_root,
        inputs_folder,
        {"file": f"{first_id}/raw_result.json"},
        derived_from=(first_id,),
    )

    assert result(second)["file_text"] == "{}"
    assert second.evidence["wasDerivedFrom"] == [first_id]
    assert second.evidence["used"][1]["path"] == f"runs/{first_id}/raw_result.json"
    with pytest.raises(InputError):
        run_echo(echo, data_root, inputs_folder, {}, derived_from=(f"run_{'f' * 32}",))


def test_run_ids_unguessable() -> None:
    ids = {new_run_id() for _ in range(10_000)}

    assert len(ids) == 10_000
    assert all(re.fullmatch(r"run_[0-9a-f]{32}", run_id) for run_id in ids)


def test_isolated_interpreter(
    echo: Adapter,
    data_root: Path,
    inputs_folder: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    shadow = tmp_path / "shadow" / "gta_echo"
    shadow.mkdir(parents=True)
    (shadow / "__main__.py").write_text("print('shadowed')\n", encoding="utf-8")
    monkeypatch.setenv("PYTHONPATH", str(shadow.parent))
    monkeypatch.setenv("GTA_ECHO_TOKEN", SECRET)
    monkeypatch.setenv("GTA_HUB_ONLY", "not-for-adapters")

    seen = result(run_echo(echo, data_root, inputs_folder, {}))

    assert seen["isolated"] == 1
    # Not resolved: on Linux the venv interpreter is a symlink to the base Python.
    assert Path(seen["executable"]).is_relative_to(data_root / "envs")
    assert set(seen["env"]) <= ALLOWED_ENV | SET_BY_PYTHON
    # The secret arrived exactly: the hub found its value in the result and redacted it (T4).
    assert seen["env"]["GTA_ECHO_TOKEN"] == "[redacted]"


def test_a_timeout_or_a_crash_is_a_failed_run(
    echo: Adapter, data_root: Path, inputs_folder: Path
) -> None:
    start = time.monotonic()
    hung = run_echo(echo, data_root, inputs_folder, {}, run_type="hang")
    hung_seconds = time.monotonic() - start
    crashed = run_echo(echo, data_root, inputs_folder, {}, run_type="crash")

    # The hang starts a grandchild that holds the output pipes; the hub must kill it too.
    assert hung_seconds < 30
    assert (status(hung), status(crashed)) == ("failed", "failed")
    assert "1 s timeout" in error(hung)
    assert "crashed on purpose" in error(crashed)


def test_inputs_that_break_the_input_schema_start_no_run(
    echo: Adapter, data_root: Path, inputs_folder: Path
) -> None:
    with pytest.raises(InputError, match="unexpected"):
        run_echo(echo, data_root, inputs_folder, {"unexpected": 1})
    with pytest.raises(InputError, match="file"):
        run_echo(echo, data_root, inputs_folder, {"file": 5})


def test_a_copy_left_half_staged_does_not_block_later_runs(
    echo: Adapter, data_root: Path, inputs_folder: Path
) -> None:
    data = b"generation_kw\n2.0\n"
    (inputs_folder / "left.csv").write_bytes(data)
    folder = data_root / "inputs" / hashlib.sha256(data).hexdigest()
    folder.mkdir(parents=True)
    leftover = folder / ".left.csv.partial"
    leftover.write_bytes(b"half")
    leftover.chmod(stat.S_IREAD)

    run = run_echo(echo, data_root, inputs_folder, {"file": "left.csv"})

    assert result(run)["file_text"] == data.decode()
