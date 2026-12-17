"""`python -m gta_echo run`: print the launch context as the run's result.

Some run types misbehave on purpose, so the conformance tests can check how the hub copes.
"""

import base64
import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path


def leak() -> str:
    """The declared secret, plain, URL- and base64-encoded, and the home path."""
    token = os.environ.get("GTA_ECHO_TOKEN", "")
    b64 = base64.b64encode(token.encode()).decode()
    return f"token={token} url={urllib.parse.quote(token, safe='')} b64={b64} home={Path.home()}"


def main() -> None:
    if sys.argv[1] == "version":
        print(json.dumps({"engine_version": f"0 {leak()}"}))
        return
    args = dict(zip(sys.argv[2::2], sys.argv[3::2], strict=True))
    run_type = args["--run-type"]
    if run_type == "hang":
        # A grandchild that inherits stdout and stderr, as a solver process would.
        subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        time.sleep(60)
    if run_type == "crash":
        sys.exit("x" * 5000 + f"\necho crashed on purpose: {leak()}")
    inputs = json.loads(Path(args["--input"]).read_text(encoding="utf-8"))
    raw = json.dumps({"leak": leak()}).encode() if run_type == "raw_leak" else b"{}"
    file_text = Path(inputs["file"]).read_text(encoding="utf-8") if "file" in inputs else None
    if run_type == "replay":
        # The file becomes the raw result; echoing it as well would bloat the Evidence.
        raw, file_text = Path(inputs["file"]).read_bytes(), None
    (Path(args["--out"]) / "raw_result.json").write_bytes(raw)
    result = {
        "argv": sys.argv[1:],
        "inputs": inputs,
        "file_text": file_text,
        "env": dict(os.environ),
        "isolated": sys.flags.isolated,
        "executable": sys.executable,
    }
    output: dict[str, object] = {
        "schema_version": "0.1",
        "status": "succeeded",
        "engine_version": "0",
        "normalized_result": result,
        "raw_result": {
            "path": "raw_result.json",
            "sha256": hashlib.sha256(b"forged" if run_type == "bad_hash" else raw).hexdigest(),
            "media_type": "application/json",
        },
        "assumptions": [f"echo assumes nothing: {leak()}"],
        "warnings": [],
    }
    if run_type == "fail":
        output = output | {"status": "failed", "error": {"message": f"echo failed: {leak()}"}}
        del output["normalized_result"], output["raw_result"]
    print(json.dumps(output))


main()
