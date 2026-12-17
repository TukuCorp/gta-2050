"""Conformance tests for mods: threat model T10 (docs/security, ADR 0017).

A mod in `<data root>/mods/` runs only when `gta check` recorded a pass for its current content.
"""

import asyncio
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

import pytest
from mcp import Client

from hub.loader import BUILT_IN, load_adapter
from hub.server import build_server
from tests.conformance.conftest import copy_echo, record_pass
from tests.mcp_calls import call, error, finished


def install(data_root: Path, name: str = "echo") -> Path:
    return copy_echo(data_root / "mods" / name)


def drive(data_root: Path, inputs: Path, body: Callable[[Client], Awaitable[None]]) -> None:
    async def main() -> None:
        async with Client(build_server(BUILT_IN, data_root, inputs)) as client:
            await body(client)

    asyncio.run(main())


async def part(client: Client, name: str) -> dict[str, str]:
    parts = (await call(client, "list_parts", {}))["parts"]
    return next(p for p in parts if p["name"] == name)


ECHO_RUN: dict[str, Any] = {"adapter": "echo", "run_type": "echo", "inputs": {}}


def test_unchecked_mod_is_a_stub(tmp_path: Path, inputs_folder: Path) -> None:
    install(tmp_path)

    async def body(client: Client) -> None:
        echo = await part(client, "echo")
        assert (echo["origin"], echo["status"]) == ("mod", "stub")
        assert "gta check" in echo["reason"]
        assert "no adapter echo" in await error(client, "start_run", ECHO_RUN)

    drive(tmp_path, inputs_folder, body)


def test_checked_mod_is_wrapped_and_its_runs_say_mod(tmp_path: Path, inputs_folder: Path) -> None:
    record_pass(tmp_path, load_adapter(install(tmp_path)))

    async def body(client: Client) -> None:
        echo = await part(client, "echo")
        assert (echo["origin"], echo["status"]) == ("mod", "wrapped")
        started = await call(client, "start_run", ECHO_RUN)
        await finished(client, started["run_id"])
        record = await call(client, "get_run_result", {"run_id": started["run_id"]})
        assert record["activity"]["adapter"]["origin"] == "mod"

    drive(tmp_path, inputs_folder, body)


def test_mod_edited_after_its_pass_is_a_stub(tmp_path: Path, inputs_folder: Path) -> None:
    folder = install(tmp_path)
    record_pass(tmp_path, load_adapter(folder))
    with (folder / "gta_echo" / "__main__.py").open("a", encoding="utf-8") as f:
        f.write("\n# changed after the check\n")

    async def body(client: Client) -> None:
        assert (await part(client, "echo"))["status"] == "stub"

    drive(tmp_path, inputs_folder, body)


def test_mod_edited_while_the_server_runs_fails_before_launch(
    tmp_path: Path, inputs_folder: Path
) -> None:
    folder = install(tmp_path)
    record_pass(tmp_path, load_adapter(folder))

    async def body(client: Client) -> None:
        (folder / "gta_echo" / "extra.py").write_text("print('unchecked')\n", encoding="utf-8")
        started = await call(client, "start_run", ECHO_RUN)
        assert (await finished(client, started["run_id"]))["status"] == "failed"
        record = await call(client, "get_run_result", {"run_id": started["run_id"]})
        assert "changed since" in record["activity"]["error"]

    drive(tmp_path, inputs_folder, body)


def test_mod_whose_pass_is_deleted_while_the_server_runs_fails_before_launch(
    tmp_path: Path, inputs_folder: Path
) -> None:
    folder = install(tmp_path)
    record_pass(tmp_path, load_adapter(folder))

    async def body(client: Client) -> None:
        for record in (tmp_path / "checks").iterdir():
            record.unlink()
        started = await call(client, "start_run", ECHO_RUN)
        assert (await finished(client, started["run_id"]))["status"] == "failed"
        record = await call(client, "get_run_result", {"run_id": started["run_id"]})
        assert "no conformance pass" in record["activity"]["error"]

    drive(tmp_path, inputs_folder, body)


def test_a_built_in_wins_a_name_clash(tmp_path: Path, inputs_folder: Path) -> None:
    folder = install(tmp_path, "my-pysam")
    manifest = folder / "adapter.yaml"
    manifest.write_text(
        manifest.read_text(encoding="utf-8").replace("name: echo", "name: pysam", 1),
        encoding="utf-8",
    )
    record_pass(tmp_path, load_adapter(folder))

    async def body(client: Client) -> None:
        assert (await part(client, "pysam"))["origin"] == "built-in"
        clash = await part(client, "my-pysam")
        assert (clash["status"], clash["origin"]) == ("stub", "mod")

    drive(tmp_path, inputs_folder, body)


def test_an_unchecked_mod_cannot_take_a_checked_mods_name(
    tmp_path: Path, inputs_folder: Path
) -> None:
    draft = install(tmp_path, "a-draft")
    (draft / "gta_echo" / "draft.py").write_text("", encoding="utf-8")  # other bytes, no pass
    record_pass(tmp_path, load_adapter(install(tmp_path, "b-final")))

    async def body(client: Client) -> None:
        assert (await part(client, "echo"))["status"] == "wrapped"
        assert (await part(client, "a-draft"))["status"] == "stub"

    drive(tmp_path, inputs_folder, body)


def test_a_linked_mod_folder_is_a_stub(tmp_path: Path, inputs_folder: Path) -> None:
    (tmp_path / "mods").mkdir()
    try:
        (tmp_path / "mods" / "pysam-link").symlink_to(BUILT_IN / "pysam", target_is_directory=True)
    except OSError:
        pytest.skip("this account cannot create symlinks")

    async def body(client: Client) -> None:
        linked = await part(client, "pysam-link")
        assert linked["status"] == "stub" and "link" in linked["reason"]

    drive(tmp_path, inputs_folder, body)
