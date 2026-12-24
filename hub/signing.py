"""Sign a report's crate with the user's own SSH key, and check a report's files (ADR 0034).

The crate holds the sha256 of the page and of every file behind it, so one signature over it covers
them all. A crate may come from someone else: nothing in it is trusted until it is checked.
"""

import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from hub import crate, runs
from hub.evidence import visible
from hub.loader import is_link, schema_error, spec_schema, write_whole
from hub.runs import InputError

NAMESPACE = "gta-report"  # ssh-keygen refuses a signature made for any other purpose
SIGNER = "signer"
KEY_TYPES = ("ssh-", "ecdsa-", "sk-")
OK, CHANGED, ABSENT = "ok", "CHANGED", "not here"


def _metadata(report: Path) -> Path:
    return crate.folder(report) / crate.METADATA


def _signature(report: Path) -> Path:
    return crate.folder(report) / f"{crate.METADATA}.sig"


def _ssh_keygen(*args: str | Path) -> list[str]:
    program = shutil.which("ssh-keygen")
    if program is None:
        raise InputError("ssh-keygen is not on the PATH; install OpenSSH")
    return [program, "-Y", *map(str, args)]


def _valid(data: bytes, *args: str | Path) -> tuple[bool, str]:
    done = subprocess.run(_ssh_keygen(*args), input=data, capture_output=True)
    return done.returncode == 0, done.stdout.decode("utf-8", "replace")


def _state(path: str, sha256: str, root: Path) -> str:
    used = spec_schema("evidence")["properties"]["used"]["items"]["properties"]["path"]
    file = root / path
    if schema_error(used, path) or file.resolve() != file:
        raise InputError("the crate names a file outside the data root, or through a link")
    if not file.exists():
        return ABSENT
    return OK if hashlib.sha256(runs.read_file(path, file)).hexdigest() == sha256 else CHANGED


def _line(value: Any) -> str:
    return " ".join(visible(str(value)).split())


def check(report: Path) -> tuple[bytes, list[tuple[str, str]]]:
    """The crate's bytes, and each file it names with its state against the crate's sha256."""
    if is_link(crate.folder(report)):
        raise InputError("the report's .crate folder is a link, which is not allowed")
    data = runs.read_file("crate", _metadata(report))
    root = report.resolve().parent.parent
    page = hashlib.sha256(runs.read_file("report", report)).hexdigest()
    # Text from the crate is kept to one line, so it cannot pass for a line gta printed.
    try:
        graph: dict[str, Any] = {e["@id"]: e for e in json.loads(data)["@graph"]}
        main = graph.pop(graph["./"]["mainEntity"]["@id"])
        files = [(_line(main["localPath"]), OK if main["sha256"] == page else CHANGED)]
        for entity in graph.values():
            if entity["@type"] == "File":
                path = entity.get("localPath")
                state = _state(path, entity["sha256"], root) if path else ABSENT
                files.append((_line(path or entity["name"]), state))
    except InputError:
        raise
    except (KeyError, TypeError, AttributeError, ValueError, RecursionError) as exc:
        raise InputError("the crate beside the report is not one gta wrote") from exc
    return data, files


def sign(report: Path, key: Path) -> Path:
    """Sign the crate, only if every file it names is here and unchanged."""
    data, files = check(report)
    if wrong := [f"{path}: {state}" for path, state in files if state != OK]:
        raise InputError(f"not signed, because its files do not match: {'; '.join(wrong)}")
    with tempfile.TemporaryDirectory() as folder:
        # A copy of the checked bytes, not stdin: ssh-keygen asks for a passphrase on the terminal.
        copy = Path(folder) / crate.METADATA
        copy.write_bytes(data)
        if subprocess.run(
            _ssh_keygen("sign", "-q", "-f", key.absolute(), "-n", NAMESPACE, copy)
        ).returncode:
            raise InputError("not signed: ssh-keygen could not use the key")
        signature = copy.with_name(f"{copy.name}.sig").read_text(encoding="ascii")
    write_whole(_signature(report), signature)
    return _signature(report)


def verify_signature(report: Path, data: bytes, signer: Path | None) -> str | None:
    """Who signed the crate's bytes, or None if nobody did. A signature that does not match, or
    not one by a key in the `signer` public key file, is an InputError."""
    signature = _signature(report)
    if not signature.exists():
        return None
    runs.read_file("signature", signature)  # refuses a link
    about = ("-n", NAMESPACE, "-s", signature.absolute())
    if signer is None:
        valid, said = _valid(data, "check-novalidate", *about)
    else:
        # Windows editors add a byte order mark, which ssh-keygen would call a bad key.
        text = signer.read_bytes().decode("utf-8-sig", "replace")
        keys = [line for line in text.splitlines() if line.startswith(KEY_TYPES)]
        if not keys:
            raise InputError(f"{signer.name} holds no SSH public key in UTF-8; give the .pub file")
        with tempfile.TemporaryDirectory() as folder:
            allowed = Path(folder) / "allowed_signers"
            allowed.write_text("".join(f"{SIGNER} {k}\n" for k in keys), encoding="utf-8")
            who = ("-f", allowed, "-I", SIGNER)
            valid, _ = _valid(data, "verify", *who, *about)
        said = f"signed by a key in {signer.name}"
    if not valid:
        raise InputError("the signature does not match this report and key")
    return said.strip()
