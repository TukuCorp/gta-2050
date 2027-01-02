"""Tests for scripts/check_adapters.py."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.check_adapters import package_module_name_map, python_adapters

ROOT = Path(__file__).resolve().parents[2]


def _require_dev_tools() -> None:
    bin_dir = str(Path(sys.executable).parent)
    has_tools = all(
        shutil.which(name, path=bin_dir) or shutil.which(name)
        for name in ("lint-imports", "deptry")
    )
    if not has_tools and os.environ.get("GTA_REQUIRE_DEV_TOOLS") != "1":
        pytest.skip("needs lint-imports and deptry (requirements-dev.txt)")


def _write_fake_repo(
    root: Path,
    *,
    alpha_code: str = "import exmod\n_ = exmod\n",
    alpha_reqs: str = "example-pkg==1.0.0\n",
    beta_code: str = "VALUE = 1\n",
) -> None:
    (root / "hub").mkdir(parents=True)
    (root / "hub" / "__init__.py").write_text("", encoding="utf-8")

    (root / "pyproject.toml").write_text(
        """[tool.deptry]
package_module_name_map = { example-pkg = "exmod" }

[tool.importlinter]
root_packages = ["hub", "gta_alpha", "gta_beta"]
include_external_packages = true

[[tool.importlinter.contracts]]
name = "the hub never imports an adapter"
type = "forbidden"
source_modules = ["hub"]
forbidden_modules = ["gta_alpha", "gta_beta"]
allow_indirect_imports = true

[[tool.importlinter.contracts]]
name = "adapters never import each other"
type = "independence"
modules = ["gta_alpha", "gta_beta"]
""",
        encoding="utf-8",
    )

    alpha = root / "adapters" / "alpha"
    (alpha / "gta_alpha").mkdir(parents=True)
    (alpha / "adapter.yaml").write_text(
        "runtime:\n  kind: python\ncommand: [python, -m, gta_alpha]\n",
        encoding="utf-8",
    )
    (alpha / "requirements.in").write_text(alpha_reqs, encoding="utf-8")
    (alpha / "gta_alpha" / "__init__.py").write_text(alpha_code, encoding="utf-8")

    beta = root / "adapters" / "beta"
    (beta / "gta_beta").mkdir(parents=True)
    (beta / "adapter.yaml").write_text(
        "runtime:\n  kind: hosted-api\ncommand: [python, -m, gta_beta]\n",
        encoding="utf-8",
    )
    (beta / "requirements.in").write_text("# stdlib only\n", encoding="utf-8")
    (beta / "gta_beta" / "__init__.py").write_text(beta_code, encoding="utf-8")

    docker_adapter = root / "adapters" / "gamma"
    docker_adapter.mkdir(parents=True)
    (docker_adapter / "adapter.yaml").write_text(
        "runtime:\n  kind: docker\ncommand: [Rscript, /adapter/run.R]\n",
        encoding="utf-8",
    )


def _run_script(repo_root: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "check_adapters.py"), str(repo_root)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def test_real_adapters_discovers_only_python_and_hosted_api() -> None:
    adapters = python_adapters(ROOT / "adapters")

    assert adapters["pysam"] == "gta_pysam"
    assert adapters["reopt-api"] == "gta_reopt_api"
    assert "pacta" not in adapters
    assert "trisk" not in adapters


@pytest.mark.parametrize(
    ("manifest", "match"),
    [
        ("[]\n", "mapping"),
        ("runtime:\n  kind: pyhton\ncommand: [python, -m, gta_x]\n", r"runtime\.kind"),
        ("runtime:\n  kind: python\ncommand: [python, script.py]\n", "command"),
        ("runtime:\n  kind: python\ncommand: [node, -m, gta_x]\n", "command"),
    ],
)
def test_invalid_adapter_manifest_raises(tmp_path: Path, manifest: str, match: str) -> None:
    bad = tmp_path / "broken"
    bad.mkdir()
    (bad / "adapter.yaml").write_text(manifest, encoding="utf-8")

    with pytest.raises(ValueError, match=match):
        python_adapters(tmp_path)


def test_package_module_name_map_formats_string_and_list(tmp_path: Path) -> None:
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text(
        '[tool.deptry]\npackage_module_name_map = { PyYAML = "yaml", foo = ["bar", "baz"] }\n',
        encoding="utf-8",
    )

    assert package_module_name_map(pyproject) == "PyYAML=yaml,foo=bar|baz"


@pytest.mark.parametrize(
    "toml_text",
    [
        '[tool.deptry]\npackage_module_name_map = "bad"\n',
        '[tool.deptry]\npackage_module_name_map = { foo = "" }\n',
        "[tool.deptry]\npackage_module_name_map = { foo = [] }\n",
        "[tool.deptry]\npackage_module_name_map = { foo = [123] }\n",
    ],
)
def test_invalid_package_module_name_map_raises(tmp_path: Path, toml_text: str) -> None:
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text(toml_text, encoding="utf-8")

    with pytest.raises(ValueError, match="package_module_name_map"):
        package_module_name_map(pyproject)


def test_check_adapters_passes_on_clean_repo(tmp_path: Path) -> None:
    _require_dev_tools()
    _write_fake_repo(tmp_path)

    proc = _run_script(tmp_path)

    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_check_adapters_fails_when_adapter_misses_dependency(tmp_path: Path) -> None:
    _require_dev_tools()
    _write_fake_repo(
        tmp_path,
        alpha_code="import missing_engine_dep\n_ = missing_engine_dep\n",
        alpha_reqs="# nothing pinned\n",
    )

    proc = _run_script(tmp_path)

    assert proc.returncode != 0
    combined = proc.stdout + proc.stderr
    assert "alpha" in combined
    assert "missing_engine_dep" in combined


def test_check_adapters_fails_on_cross_adapter_import(tmp_path: Path) -> None:
    _require_dev_tools()
    _write_fake_repo(
        tmp_path,
        beta_code="import gta_alpha\n_ = gta_alpha\n",
    )

    proc = _run_script(tmp_path)

    assert proc.returncode != 0
    combined = proc.stdout + proc.stderr
    assert "adapters never import each other" in combined


def test_check_adapters_passes_on_this_repo() -> None:
    _require_dev_tools()

    proc = _run_script(ROOT)

    assert proc.returncode == 0, proc.stdout + proc.stderr
