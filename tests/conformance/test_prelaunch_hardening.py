"""Regression tests for the M6 pre-launch security and correctness audit of hub/ (#42)."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from hub import evidence, runner, runs, staging
from hub.loader import Adapter, LoadError, load_adapter
from hub.runs import InputError
from tests.conformance.conftest import copy_echo, record_pass
from tests.conformance.echo_runs import error, run_echo, status


def test_doctor_refuses_a_mod_edited_after_startup(tmp_path: Path) -> None:
    # T10 / ADR 0017: engine_version must re-check the conformance pass before running a mod.
    data_root = tmp_path / "data"
    mod_folder = copy_echo(data_root / "mods" / "echo")
    mod = load_adapter(mod_folder)
    record_pass(data_root, mod)
    # Tamper with the mod after startup (its loaded content_hash no longer matches disk).
    (mod_folder / "tampered.txt").write_text("changed", encoding="utf-8")

    with pytest.raises(runner.RunError, match="changed since it was loaded"):
        runner.engine_version(mod, data_root)


@pytest.mark.parametrize("alias", ["INPUT.JSON", "input.json.", "Evidence.JSON.."])
def test_hub_file_guard_covers_windows_aliases(tmp_path: Path, alias: str) -> None:
    # T2: Windows and macOS ignore case, and Windows drops trailing dots, so each alias opens
    # a hub file.
    run_folder, own = runs.create(tmp_path, {"x": 1})
    raw = {"path": alias, "sha256": own["sha256"]}

    with pytest.raises(InputError, match="hub's own files"):
        runs.raw_file("raw result", run_folder, raw)


def test_a_relative_data_root_becomes_absolute(
    inputs_folder: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)

    assert runner.Runner(Path("rel-data"), inputs_folder).data_root == tmp_path / "rel-data"


def test_build_env_handles_venv_failure_without_type_error(tmp_path: Path) -> None:
    # A failing `python -m venv` must raise RunError, never TypeError from bytes stderr.
    data_root = tmp_path / "data"
    adapter = load_adapter(copy_echo(tmp_path / "echo"))
    envs = data_root / "envs"
    envs.mkdir(parents=True)
    # A plain file at envs/<name> is ignored by shutil.rmtree and makes `python -m venv` fail.
    (envs / adapter.manifest["name"]).write_text("blocker", encoding="utf-8")

    with pytest.raises(runner.RunError, match="building its environment failed"):
        runner.adapter_python(adapter, data_root)


@pytest.mark.parametrize(
    "schema_text",
    ["true", json.dumps({"type": "object", "properties": {"x": True}})],
    ids=["boolean-root", "boolean-property"],
)
def test_boolean_json_schema_is_rejected_as_load_error(tmp_path: Path, schema_text: str) -> None:
    folder = copy_echo(tmp_path / "bad-schema")
    (folder / "schemas" / "echo.input.json").write_text(schema_text, encoding="utf-8")

    with pytest.raises(LoadError):
        load_adapter(folder)


def test_a_secret_in_a_result_field_name_fails_the_run(
    echo: Adapter, data_root: Path, inputs_folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # T4: renaming the key would break the result schema or merge two fields into one.
    monkeypatch.setenv("GTA_ECHO_TOKEN", "file_text")

    run = run_echo(echo, data_root, inputs_folder, {})

    assert status(run) == "failed"
    assert "secret in a field name" in error(run)
    assert run.evidence["entity"] == {}
    assert "file_text" not in json.dumps(run.evidence)


def test_a_non_ascii_data_root_can_build_an_environment(tmp_path: Path) -> None:
    # A user name such as José puts a non-ASCII character in every environment path.
    adapter = load_adapter(copy_echo(tmp_path / "echo"))

    assert runner.adapter_python(adapter, tmp_path / "José").is_file()


def test_a_pip_config_in_the_locale_encoding_still_builds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Windows saves pip.ini in the ANSI code page, which pip cannot read in UTF-8 mode.
    config = tmp_path / "pip.ini"
    config.write_text("[global]\n# José\n", encoding="locale")
    monkeypatch.setenv("PIP_CONFIG_FILE", str(config))
    monkeypatch.delenv("PYTHONUTF8", raising=False)
    adapter = load_adapter(copy_echo(tmp_path / "echo"))

    assert runner.adapter_python(adapter, tmp_path / "data").is_file()


def test_a_linked_data_root_keeps_its_own_path(
    echo: Adapter, inputs_folder: Path, tmp_path: Path
) -> None:
    # `~` redaction matches the home path as written, so the hub must not follow a link out of it.
    target = tmp_path / "elsewhere"
    target.mkdir()
    link = tmp_path / "gta"
    if sys.platform == "win32":
        subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], check=True)
    else:
        os.symlink(target, link, target_is_directory=True)
    schema = echo.schemas["schemas/echo.input.json"]

    staged = staging.stage_inputs(schema, {"file": "profile.csv"}, link, inputs_folder)

    assert runner.Runner(link, inputs_folder).data_root == link
    assert Path(staged.inputs["file"]).is_relative_to(link)


@pytest.mark.parametrize("pythonutf8", [None, "0"], ids=["unset", "zero"])
def test_build_child_pins_utf8_stdio(
    monkeypatch: pytest.MonkeyPatch, pythonutf8: str | None
) -> None:
    if pythonutf8 is None:
        monkeypatch.delenv("PYTHONUTF8", raising=False)
    else:
        monkeypatch.setenv("PYTHONUTF8", pythonutf8)
    monkeypatch.delenv("PYTHONIOENCODING", raising=False)

    out = runner._child_stdout(  # pyright: ignore[reportPrivateUsage]
        [sys.executable, "-c", "import os; print(os.environ.get('PYTHONIOENCODING', ''))"]
    )
    assert out.strip() == "utf-8"

    home = str(Path.home())
    with pytest.raises(subprocess.CalledProcessError) as exc_info:
        runner._child_stdout(  # pyright: ignore[reportPrivateUsage]
            [
                sys.executable,
                "-c",
                f"import sys; sys.stderr.write({f'{home}/José/Łódź'!r}); sys.exit(1)",
            ]
        )
    assert "José/Łódź" in exc_info.value.stderr
    assert evidence.without_home(exc_info.value.stderr) == "~/José/Łódź"


@pytest.mark.parametrize("bad_output", ["not json", "null"], ids=["invalid-json", "non-string"])
def test_build_env_turns_bad_purelib_output_into_run_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, bad_output: str
) -> None:
    adapter = load_adapter(copy_echo(tmp_path / "echo"))

    def fake_child(argv: list[str]) -> str:
        return bad_output if "-c" in argv else ""

    monkeypatch.setattr(runner, "_child_stdout", fake_child)

    with pytest.raises(runner.RunError, match="building its environment failed"):
        runner.adapter_python(adapter, tmp_path / "data")


def test_adapter_argv_enables_utf8_mode(echo: Adapter) -> None:
    argv = runner._python_argv(echo, Path(sys.executable), ["version"])  # pyright: ignore[reportPrivateUsage]
    assert argv[1:4] == ["-I", "-X", "utf8"]

    env = {**os.environ, "PYTHONUTF8": "0"}
    proc = subprocess.run(
        [*argv[:4], "-c", "import sys; print(sys.flags.utf8_mode)"],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    )
    assert proc.stdout.strip() == "1"


@pytest.mark.parametrize(
    ("run_type", "secret", "custom_media"),
    [
        ("echo", "raw_result", False),
        ("echo", "x-secret-media-type", True),
        ("bad_hash", "raw_result", False),
    ],
    ids=["path", "media-type", "before-raw-file"],
)
def test_a_secret_in_raw_result_metadata_fails_the_run(
    echo: Adapter,
    data_root: Path,
    inputs_folder: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    run_type: str,
    secret: str,
    custom_media: bool,
) -> None:
    adapter = echo
    run_data_root = data_root
    if custom_media:
        run_data_root = tmp_path / "data"
        folder = copy_echo(tmp_path / "echo-media")
        main_py = folder / "gta_echo" / "__main__.py"
        main_py.write_text(
            main_py.read_text(encoding="utf-8").replace(
                '"media_type": "application/json"', f'"media_type": "application/{secret}"'
            ),
            encoding="utf-8",
        )
        adapter = load_adapter(folder)
        record_pass(run_data_root, adapter)
    monkeypatch.setenv("GTA_ECHO_TOKEN", secret)

    run = run_echo(adapter, run_data_root, inputs_folder, {}, run_type=run_type)

    assert status(run) == "failed"
    assert "raw result metadata contains a declared secret" in error(run)
    assert run.evidence["entity"] == {}
    assert secret not in json.dumps(run.evidence)
