"""Run import-linter and per-adapter deptry from adapters/*/adapter.yaml."""

import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any, cast

import yaml

PYTHON_RUNTIMES = frozenset({"python", "hosted-api"})
KNOWN_RUNTIMES = PYTHON_RUNTIMES | {"docker"}
DEFAULT_ROOT = Path(__file__).resolve().parents[1]


def python_adapters(adapters_root: Path) -> dict[str, str]:
    """Return {folder_name: package_name} for Python and hosted-api adapters."""
    adapters: dict[str, str] = {}
    for path in sorted(adapters_root.glob("*/adapter.yaml")):
        doc: Any = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(doc, dict):
            raise ValueError(f"{path}: adapter manifest must be a YAML mapping")
        manifest = cast(dict[str, Any], doc)
        runtime: Any = manifest.get("runtime")
        if not isinstance(runtime, dict):
            raise ValueError(f"{path}: adapter manifest missing runtime mapping")
        kind: Any = cast(dict[str, Any], runtime).get("kind")
        if not isinstance(kind, str) or kind not in KNOWN_RUNTIMES:
            raise ValueError(f"{path}: unknown runtime.kind {kind!r}")
        if kind not in PYTHON_RUNTIMES:
            continue
        command_raw: Any = manifest.get("command")
        if not isinstance(command_raw, list):
            raise ValueError(f"{path}: python adapter command must be [python, -m, <package>]")
        command = cast(list[Any], command_raw)
        if (
            len(command) < 3
            or command[0] != "python"
            or command[1] != "-m"
            or not isinstance(command[2], str)
            or not command[2].strip()
        ):
            raise ValueError(f"{path}: python adapter command must be [python, -m, <package>]")
        adapters[path.parent.name] = command[2].strip()
    if not adapters:
        raise ValueError(f"no Python adapters found under {adapters_root}")
    return adapters


def package_module_name_map(pyproject_path: Path) -> str | None:
    """Format [tool.deptry].package_module_name_map for deptry's CLI flag."""
    if not pyproject_path.is_file():
        return None
    doc = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
    deptry_cfg: Any = doc.get("tool", {}).get("deptry", {})
    if not isinstance(deptry_cfg, dict) or "package_module_name_map" not in deptry_cfg:
        return None
    raw: Any = cast(dict[str, Any], deptry_cfg)["package_module_name_map"]
    if not isinstance(raw, dict):
        raise ValueError(f"{pyproject_path}: package_module_name_map must be a TOML table")
    if not raw:
        return None
    pairs: list[str] = []
    for package, modules in cast(dict[str, Any], raw).items():
        if isinstance(modules, str) and modules.strip():
            pairs.append(f"{package}={modules.strip()}")
        elif isinstance(modules, list) and modules:
            items = cast(list[Any], modules)
            if not all(isinstance(item, str) and item.strip() for item in items):
                raise ValueError(
                    f"{pyproject_path}: package_module_name_map[{package!r}] "
                    "must contain non-empty strings"
                )
            pairs.append(f"{package}={'|'.join(str(item).strip() for item in items)}")
        else:
            raise ValueError(
                f"{pyproject_path}: package_module_name_map[{package!r}] "
                "must be a non-empty string or list"
            )
    return ",".join(pairs)


def _find_tool(name: str) -> str:
    bin_dir = str(Path(sys.executable).parent)
    found = shutil.which(name, path=bin_dir) or shutil.which(name)
    if found is None:
        raise FileNotFoundError(
            f"{name} not found; install requirements-dev.txt into this environment"
        )
    return found


def run_checks(root: Path = DEFAULT_ROOT) -> int:
    """Run import-linter across all Python adapters and deptry inside each one."""
    adapters = python_adapters(root / "adapters")
    lint_imports = _find_tool("lint-imports")
    deptry = _find_tool("deptry")
    name_map = package_module_name_map(root / "pyproject.toml")

    failed: list[str] = []

    print(f"=== import-linter ({len(adapters)} adapters) ===", flush=True)
    adapter_paths = [str(root / "adapters" / name) for name in adapters]
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(adapter_paths)}
    if subprocess.run([lint_imports], cwd=root, env=env, check=False).returncode != 0:
        failed.append("import-linter")

    for name, pkg in adapters.items():
        print(f"=== deptry: adapters/{name} ({pkg}) ===", flush=True)
        cmd = [
            deptry,
            ".",
            "--requirements-files",
            "requirements.in",
            "--known-first-party",
            pkg,
        ]
        if name_map is not None:
            cmd += ["--package-module-name-map", name_map]
        if subprocess.run(cmd, cwd=root / "adapters" / name, check=False).returncode != 0:
            failed.append(f"deptry: adapters/{name}")

    if failed:
        print(f"FAILED: {', '.join(failed)}", file=sys.stderr, flush=True)
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    root = Path(args[0]).resolve() if args else DEFAULT_ROOT
    return run_checks(root)


if __name__ == "__main__":
    raise SystemExit(main())
