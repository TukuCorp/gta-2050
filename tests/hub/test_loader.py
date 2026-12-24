import hashlib
import json
import os
import shutil
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from hub.cli import app
from hub.loader import (
    LoadError,
    Parts,
    content_hash,
    discover_parts,
    load_adapter,
    load_view,
    record_pass,
)

EXAMPLES = Path(__file__).resolve().parents[2] / "spec" / "examples"
ADAPTERS = ["pysam", "reopt-api", "pacta", "trisk", "opendss-hca", "pandapower-n1"]
SCHEMA = {"$schema": "https://json-schema.org/draft/2020-12/schema", "type": "object"}


def make_adapter(root: Path, name: str = "pysam") -> Path:
    folder = root / name
    folder.mkdir()
    real = EXAMPLES.parents[1] / "adapters" / name / "adapter.yaml"  # an example until it exists
    source = real if real.is_file() else EXAMPLES / f"{name}.adapter.yaml"
    shutil.copy(source, folder / "adapter.yaml")
    manifest = yaml.safe_load((folder / "adapter.yaml").read_text(encoding="utf-8"))
    for run_type in manifest["run_types"]:
        for key in ("input_schema", "result_schema"):
            path = folder / run_type[key]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(SCHEMA), encoding="utf-8")
    return folder


def spec_hash(folder: Path) -> str:
    """The content hash exactly as spec/README.md defines it, written independently of the hub."""
    lines: list[bytes] = []
    for path in folder.rglob("*"):
        parts = path.relative_to(folder).parts
        if path.is_file() and "__pycache__" not in parts and ".git" not in parts:
            rel = "/".join(parts).encode()
            lines.append(
                rel + b"\0" + hashlib.sha256(path.read_bytes()).hexdigest().encode() + b"\n"
            )
    return hashlib.sha256(b"".join(sorted(lines))).hexdigest()


def edit_manifest(folder: Path, **changes: object) -> None:
    path = folder / "adapter.yaml"
    manifest = yaml.safe_load(path.read_text(encoding="utf-8"))
    manifest.update(changes)
    path.write_text(yaml.safe_dump(manifest), encoding="utf-8")


@pytest.mark.parametrize("name", ADAPTERS)
def test_every_spec_example_loads_with_the_spec_content_hash(tmp_path: Path, name: str) -> None:
    folder = make_adapter(tmp_path, name)

    adapter = load_adapter(folder)

    assert adapter.manifest["name"] == name
    assert adapter.content_hash == spec_hash(folder)


def test_content_hash_skips_caches_and_changes_with_any_byte(tmp_path: Path) -> None:
    folder = make_adapter(tmp_path)
    before = content_hash(folder)
    (folder / "__pycache__").mkdir()
    (folder / "__pycache__" / "x.pyc").write_bytes(b"cache")
    (folder / ".git").mkdir()
    (folder / ".git" / "HEAD").write_bytes(b"ref")
    unchanged = content_hash(folder)
    manifest = folder / "adapter.yaml"
    manifest.write_bytes(manifest.read_bytes().replace(b"\n", b"\r\n"))

    assert unchanged == before
    assert content_hash(folder) != before


def test_an_invalid_manifest_is_rejected_with_the_failing_field(tmp_path: Path) -> None:
    folder = make_adapter(tmp_path)
    edit_manifest(folder, name="Not-Valid")

    with pytest.raises(LoadError, match="name"):
        load_adapter(folder)


def test_a_missing_manifest_or_run_type_schema_is_rejected(tmp_path: Path) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    folder = make_adapter(tmp_path)
    (folder / "schemas" / "ppa_single_owner.result.json").unlink()

    with pytest.raises(LoadError, match="adapter.yaml"):
        load_adapter(empty)
    with pytest.raises(LoadError, match="ppa_single_owner.result.json"):
        load_adapter(folder)


def test_a_run_type_schema_must_itself_be_a_valid_json_schema(tmp_path: Path) -> None:
    folder = make_adapter(tmp_path)
    (folder / "schemas" / "ppa_single_owner.input.json").write_text('{"type": 5}', encoding="utf-8")

    with pytest.raises(LoadError, match="ppa_single_owner.input.json"):
        load_adapter(folder)


@pytest.mark.parametrize(
    "schema",
    [
        {"type": "object", "properties": {"f": {"format": "gta-file"}}},
        {"type": "object", "properties": {"f": {"type": ["string", "null"], "format": "gta-file"}}},
        {
            "properties": {
                "fs": {"type": "array", "items": {"type": "string", "format": "gta-file"}}
            }
        },
        {"oneOf": [{"properties": {"f": {"type": "string", "format": "gta-file"}}}]},
    ],
)
def test_a_file_input_must_be_a_top_level_string(tmp_path: Path, schema: dict[str, object]) -> None:
    """The hub stages only top-level string `gta-file` properties, so it rejects any other kind."""
    folder = make_adapter(tmp_path)
    path = folder / "schemas" / "ppa_single_owner.input.json"
    path.write_text(json.dumps(schema), encoding="utf-8")

    with pytest.raises(LoadError, match="gta-file"):
        load_adapter(folder)


def test_yaml_tags_that_run_python_never_run(tmp_path: Path) -> None:
    folder = make_adapter(tmp_path)
    marker = tmp_path / "marker"
    (folder / "adapter.yaml").write_text(
        f"!!python/object/apply:os.mkdir [{json.dumps(str(marker))}]\n", encoding="utf-8"
    )

    with pytest.raises(LoadError, match="constructor"):
        load_adapter(folder)
    assert not marker.exists()


@pytest.mark.parametrize(
    "text",
    [
        b"name: &a x\nversion: *a\n",  # aliases can expand exponentially
        b"description: 2024-13-45\n",  # PyYAML raises ValueError building the date
        b"name: \xff\n",  # not UTF-8
        b"[" * 5000,  # deeper than the parser's recursion limit
    ],
)
def test_hostile_yaml_is_a_load_error_not_a_crash(tmp_path: Path, text: bytes) -> None:
    folder = make_adapter(tmp_path)
    (folder / "adapter.yaml").write_bytes(text)

    with pytest.raises(LoadError, match="adapter.yaml"):
        load_adapter(folder)


def test_a_schema_in_a_folder_the_hash_skips_is_rejected(tmp_path: Path) -> None:
    folder = make_adapter(tmp_path)
    (folder / ".git").mkdir()
    (folder / ".git" / "in.json").write_text(json.dumps(SCHEMA), encoding="utf-8")
    manifest = yaml.safe_load((folder / "adapter.yaml").read_text(encoding="utf-8"))
    manifest["run_types"][0]["input_schema"] = ".git/in.json"
    (folder / "adapter.yaml").write_text(yaml.safe_dump(manifest), encoding="utf-8")

    with pytest.raises(LoadError, match="not found among the hashed files"):
        load_adapter(folder)


def test_a_schema_path_that_is_a_folder_is_a_load_error(tmp_path: Path) -> None:
    folder = make_adapter(tmp_path)
    schema = folder / "schemas" / "ppa_single_owner.input.json"
    schema.unlink()
    schema.mkdir()

    with pytest.raises(LoadError, match="ppa_single_owner.input.json"):
        load_adapter(folder)


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="FIFOs are POSIX only")
def test_a_fifo_fails_the_load_instead_of_hanging(tmp_path: Path) -> None:
    folder = make_adapter(tmp_path)
    os.mkfifo(folder / "pipe")  # pyright: ignore[reportAttributeAccessIssue, reportUnknownMemberType]

    with pytest.raises(LoadError, match="pipe: not a regular file"):
        load_adapter(folder)


@pytest.mark.parametrize("where", ["schemas/link.txt", "linked_dir", "__pycache__", ".git"])
def test_a_symlink_anywhere_in_the_folder_fails_the_load(tmp_path: Path, where: str) -> None:
    folder = make_adapter(tmp_path)
    target = tmp_path / ("outside.txt" if where.endswith(".txt") else "outside")
    if where.endswith(".txt"):
        target.write_text("not part of the adapter", encoding="utf-8")
    else:
        target.mkdir()
    try:
        os.symlink(target, folder / where, target_is_directory=target.is_dir())
    except OSError:
        pytest.skip("this account cannot create symlinks (Windows without developer mode)")

    with pytest.raises(LoadError, match=f"{where}: symlinks are not allowed"):
        load_adapter(folder)


@pytest.mark.skipif(sys.platform != "win32", reason="junctions are Windows only")
def test_a_windows_junction_fails_the_load(tmp_path: Path) -> None:
    folder = make_adapter(tmp_path)
    (tmp_path / "outside").mkdir()
    subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(folder / "junction"), str(tmp_path / "outside")],
        check=True,
        capture_output=True,
    )

    with pytest.raises(LoadError, match="junction: symlinks are not allowed"):
        load_adapter(folder)


def test_gta_check_fails_with_the_reason(tmp_path: Path) -> None:
    folder = make_adapter(tmp_path)
    edit_manifest(folder, name="Not-Valid")

    result = CliRunner().invoke(app, ["check", str(folder)])

    assert result.exit_code == 1
    assert "name" in result.output


def test_a_second_adapter_with_a_taken_name_is_a_stub_not_a_replacement(tmp_path: Path) -> None:
    mods = tmp_path / "mods"
    mods.mkdir()
    first = make_adapter(mods, "pysam")
    shutil.copytree(first, mods / "zz-copy")
    record_pass(load_adapter(first), tmp_path, {"name": "pysam"})

    parts = discover_parts(tmp_path, built_in=tmp_path / "no-builtins")

    assert parts.adapters["pysam"].folder == first
    assert [stub["name"] for stub in parts.stubs] == ["zz-copy"]
    assert "pysam" in parts.stubs[0]["reason"]


@pytest.mark.skipif(
    sys.platform == "win32" or os.geteuid() == 0, reason="needs permission bits that bind this user"
)
def test_a_folder_the_hub_cannot_search_is_one_stub(tmp_path: Path) -> None:
    mods = tmp_path / "mods"
    mods.mkdir()
    folder = make_adapter(mods)
    folder.chmod(0o600)
    try:
        parts = discover_parts(tmp_path, built_in=tmp_path / "no-builtins")
    finally:
        folder.chmod(0o700)

    assert (parts.adapters, parts.views) == ({}, {})
    assert [stub["name"] for stub in parts.stubs] == ["pysam"]


def test_discover_parts_loads_adapters_views_and_stubs_listing_mods_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    mods = tmp_path / "mods"
    mods.mkdir()
    good_adapter = make_adapter(mods, "pysam")
    record_pass(load_adapter(good_adapter), tmp_path, {"name": "pysam"})

    good_view = mods / "good-view"
    good_view.mkdir()
    (good_view / "view.yaml").write_text(
        'schema_version: "0.1"\nname: good-view\nversion: 0.1.0\ndescription: Good view.\n',
        encoding="utf-8",
    )
    (good_view / "view.py").write_text("print('{}')\n", encoding="utf-8")
    record_pass(load_view(good_view), tmp_path, {"name": "good-view"})

    bad_adapter = mods / "bad-adapter"
    bad_adapter.mkdir()
    (bad_adapter / "adapter.yaml").write_text("name: [", encoding="utf-8")

    bad_view = mods / "bad-view"
    bad_view.mkdir()
    (bad_view / "view.yaml").write_text(
        'schema_version: "0.1"\nname: bad-view\nversion: 0.1.0\ndescription: Missing view.py.\n',
        encoding="utf-8",
    )

    real_iterdir = Path.iterdir
    mods_listings = 0

    def counting_iterdir(self: Path) -> Iterator[Path]:
        nonlocal mods_listings
        if self == mods:
            mods_listings += 1
        return real_iterdir(self)

    monkeypatch.setattr(Path, "iterdir", counting_iterdir)

    parts = discover_parts(tmp_path, built_in=tmp_path / "no-builtins")

    assert isinstance(parts, Parts)
    assert list(parts.adapters) == ["pysam"]
    assert list(parts.views) == ["good-view"]
    assert {(s["name"], s["kind"], s["origin"]) for s in parts.stubs} == {
        ("bad-adapter", "adapter", "mod"),
        ("bad-view", "report-view", "mod"),
    }
    assert mods_listings == 1
