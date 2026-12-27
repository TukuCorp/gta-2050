"""Start `gta serve` as an MCP client would and print its tools: python smoke.py <path to gta>"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as root:
    server = subprocess.Popen(
        [str(Path(sys.argv[1]).resolve()), "serve", "--data-root", root],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    )
    assert server.stdin and server.stdout

    def send(**message: object) -> None:
        server.stdin.write(json.dumps({"jsonrpc": "2.0", **message}) + "\n")
        server.stdin.flush()

    client = {"name": "smoke", "version": "0"}
    params = {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": client}
    try:
        send(id=1, method="initialize", params=params)
        print(json.loads(server.stdout.readline())["result"]["serverInfo"])
        send(method="notifications/initialized")
        send(id=2, method="tools/list")
        print([tool["name"] for tool in json.loads(server.stdout.readline())["result"]["tools"]])
    finally:
        server.kill()
        server.wait()
