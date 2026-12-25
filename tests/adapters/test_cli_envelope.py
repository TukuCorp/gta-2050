"""Every built-in Python/hosted-API adapter obeys the CLI envelope in spec/README.md (#141 item 6).

Adapters never import each other (DEC-018); each Python one carries its own identical copy of
`kit.py`. One test module pins that and the CLI envelope (`version`, unknown `--run-type`, and
schema-valid `failed` output on bad input) across every built-in Python adapter, sharing
`tests/adapters/conftest.py`'s session `data_root`.
"""

import json
import os
import subprocess
from pathlib import Path

import pytest

from hub.loader import Adapter, load_adapter, schema_error, spec_schema
from hub.runner import adapter_python

ROOT = Path(__file__).resolve().parents[2]
ENV_ALLOWLIST = ("PATH", "SYSTEMROOT", "TEMP", "TMP", "HOME", "USERPROFILE", "LANG", "LC_ALL")
PYTHON_ADAPTERS = [
    adapter
    for folder in sorted((ROOT / "adapters").iterdir())
    if folder.is_dir()
    and (folder / "adapter.yaml").is_file()
    and (adapter := load_adapter(folder)).manifest["runtime"]["kind"] in ("python", "hosted-api")
]
RUN_TYPES = [
    (adapter, rt["name"]) for adapter in PYTHON_ADAPTERS for rt in adapter.manifest["run_types"]
]


def _invoke(
    adapter: Adapter, data_root: Path, args: list[str], *, cwd: Path, extra_env: dict[str, str]
) -> subprocess.CompletedProcess[str]:
    py = adapter_python(adapter, data_root)
    command = [str(py), "-I", *adapter.manifest["command"][1:], *args]
    env = {k: os.environ[k] for k in ENV_ALLOWLIST if k in os.environ} | extra_env
    return subprocess.run(
        command,
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )


def test_built_in_python_adapters_are_discovered() -> None:
    assert PYTHON_ADAPTERS, "expected built-in Python or hosted-API adapters under adapters/"


def test_every_python_adapter_ships_the_same_kit() -> None:
    kits: dict[str, bytes] = {}
    for adapter in PYTHON_ADAPTERS:
        package = adapter.manifest["command"][-1]
        kit_path = adapter.folder / package / "kit.py"
        assert kit_path.is_file(), f"{adapter.manifest['name']} is missing {kit_path.name}"
        kits[adapter.manifest["name"]] = kit_path.read_bytes()
    assert len(set(kits.values())) == 1, "adapter kit.py copies diverged"


@pytest.mark.parametrize("adapter", PYTHON_ADAPTERS, ids=lambda a: a.manifest["name"])
def test_every_python_adapter_answers_version(
    adapter: Adapter, data_root: Path, tmp_path: Path
) -> None:
    proc = _invoke(adapter, data_root, ["version"], cwd=tmp_path, extra_env={})

    assert proc.returncode == 0, proc.stderr
    payload = json.loads(proc.stdout)
    assert set(payload) == {"engine_version"}
    assert isinstance(payload["engine_version"], str) and payload["engine_version"].strip()


@pytest.mark.parametrize("adapter", PYTHON_ADAPTERS, ids=lambda a: a.manifest["name"])
def test_every_python_adapter_rejects_an_unknown_run_type(
    adapter: Adapter, data_root: Path, tmp_path: Path
) -> None:
    missing = tmp_path / "missing.json"
    args = [
        "run",
        "--run-type",
        "no_such_run_type",
        "--input",
        str(missing),
        "--out",
        str(tmp_path),
    ]

    proc = _invoke(adapter, data_root, args, cwd=tmp_path, extra_env={})

    assert proc.returncode != 0


@pytest.mark.parametrize(
    ("adapter", "run_type"),
    RUN_TYPES,
    ids=lambda item: item.manifest["name"] if isinstance(item, Adapter) else str(item),
)
@pytest.mark.parametrize("bad_case", ["missing_file", "invalid_json"])
def test_every_python_adapter_returns_a_valid_failed_envelope_on_bad_input(
    adapter: Adapter, run_type: str, data_root: Path, tmp_path: Path, bad_case: str
) -> None:
    input_path = tmp_path / "input.json"
    if bad_case == "invalid_json":
        input_path.write_text("{not valid json", encoding="utf-8")
    # Provide dummy declared secrets so hosted-API adapters reach input parsing instead of failing
    # on a missing key before reading --input.
    secrets = {item["env"]: "dummy-secret-value" for item in adapter.manifest.get("secrets", [])}
    args = ["run", "--run-type", run_type, "--input", str(input_path), "--out", str(tmp_path)]

    proc = _invoke(adapter, data_root, args, cwd=tmp_path, extra_env=secrets)

    assert proc.returncode == 0, proc.stderr
    output = json.loads(proc.stdout)
    assert schema_error(spec_schema("run-output"), output) is None, output
    assert output["status"] == "failed"
    for secret in secrets.values():
        assert secret not in proc.stdout and secret not in proc.stderr
