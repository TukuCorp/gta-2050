"""Call the hub's MCP tools from an in-process client, as an agent would."""

import asyncio
import time
from typing import Any

from mcp import Client


async def call(client: Client, tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
    result = await client.call_tool(tool, arguments)
    assert not result.is_error, result.content
    assert result.structured_content is not None
    return result.structured_content


async def error(client: Client, tool: str, arguments: dict[str, Any]) -> str:
    result = await client.call_tool(tool, arguments)
    assert result.is_error
    return " ".join(getattr(block, "text", "") for block in result.content)


async def finished(client: Client, run_id: str) -> dict[str, Any]:
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        status = await call(client, "get_run_status", {"run_id": run_id})
        if status["status"] in ("succeeded", "failed"):
            return status
        await asyncio.sleep(0.2)
    raise AssertionError(f"{run_id} did not finish")
