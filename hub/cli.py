"""The `gta` command."""

from importlib.resources import files
from pathlib import Path
from typing import Annotated

import typer

from hub import signing
from hub.check import CheckError
from hub.check import check as run_check
from hub.doctor import doctor as run_doctor
from hub.loader import (
    BUILT_IN,
    LoadError,
    discover_parts,
    discover_views,
    is_view,
    load_adapter,
    load_view,
)
from hub.runs import InputError

app = typer.Typer(no_args_is_help=True)
DATA_ROOT = Path.home() / "gta"
# Inside the hub package, because the wheel ships only `hub/`.
SKILL = files("hub") / "skills" / "wrap-climate-tool" / "SKILL.md"


def _print_skill(value: bool) -> None:
    if value:
        typer.echo(SKILL.read_text(encoding="utf-8"), nl=False)
        raise typer.Exit


@app.callback()
def main(
    _skill: Annotated[
        bool,
        typer.Option(
            "--skill",
            callback=_print_skill,
            is_eager=True,
            help="Print the guide an agent follows to wrap a climate tool as a mod.",
        ),
    ] = False,
) -> None:
    """gta: a thin MCP hub over CLI adapters for climate and transition tools."""


DataRoot = Annotated[Path | None, typer.Option(help="Where runs live [default: ~/gta].")]


@app.command()
def check(folder: Path, data_root: DataRoot = None) -> None:
    """Run the conformance check: load the folder, run its examples (an adapter's are in its
    examples/ folder; a report view draws gta's example Evidence), and record a pass for its
    content hash in the data root, which must be the one `gta serve` uses. Mods are trusted
    code: this runs the folder's own code."""
    try:
        part = load_view(folder) if is_view(folder) else load_adapter(folder)
        typer.echo(f"{part.manifest['name']} {part.content_hash}: running examples", err=True)
        record = run_check(part, (data_root or DATA_ROOT).absolute())
    except (LoadError, CheckError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(1) from exc
    typer.echo(f"passed; recorded in {record}")


@app.command()
def doctor(data_root: DataRoot = None) -> None:
    """Check Python, Docker, each adapter's engine and each declared secret; print a fix for
    each problem. Secrets are shown as set or not, never their values."""
    typer.echo(
        "Checking; building an adapter environment the first time can take minutes.", err=True
    )
    data_root = (data_root or DATA_ROOT).absolute()
    adapters, stubs = discover_parts(data_root)
    report = run_doctor(adapters, stubs + discover_views(data_root)[1], data_root)
    for check in report["checks"]:
        label = "ok" if check["ok"] else "warn" if check.get("warning") else "FAIL"
        typer.echo(f"{label:<6}{check['check']}: {check['detail']}")
        if not check["ok"]:
            typer.echo(f"      fix: {check['fix']}")
    if not report["ok"]:
        raise typer.Exit(1)


@app.command()
def sign(
    report: Path,
    key: Annotated[Path, typer.Option(help="Your private SSH key, such as ~/.ssh/id_ed25519.")],
) -> None:
    """Sign a report and every file behind it with your own SSH key. The signature goes in the
    report's .crate folder; it says whose key signed, not that the results are right."""
    try:
        signature = signing.sign(report.expanduser(), key.expanduser())
    except (InputError, OSError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(1) from exc
    typer.echo(f"signed; send the report with its {signature.parent.name} folder")


@app.command()
def verify(
    report: Path,
    signer: Annotated[
        Path | None, typer.Option(help="The public key file you expect it to be signed with.")
    ] = None,
) -> None:
    """Check a report's signature, and each file its crate names against the recorded sha256."""
    report, signer = report.expanduser(), signer and signer.expanduser()
    try:
        data, files = signing.check(report)
        for path, state in files:
            typer.echo(f"{state:<10}{path}")
        said = signing.verify_signature(report, data, signer)
    except (InputError, OSError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(1) from exc
    states = [state for _, state in files]
    if changed := states.count(signing.CHANGED):
        typer.echo(f"FAILED: {changed} of {len(states)} files changed since the report was made")
        raise typer.Exit(1)
    if absent := states.count(signing.ABSENT):
        typer.echo(f"{absent} of {len(states)} files could not be checked")
    typer.echo(said or "NOT SIGNED: anyone could have changed this report and its hashes")
    if said and not signer:
        typer.echo("This does not say whose key it is; pass --signer with the key you expect.")
    if signer and not said:
        raise typer.Exit(1)


@app.command()
def serve(
    data_root: DataRoot = None,
    inputs: Annotated[
        Path | None,
        typer.Option(help="Where file inputs are read [default: <data root>/my-inputs]."),
    ] = None,
) -> None:
    """Serve the hub's MCP tools over stdio, for an MCP client to start."""
    from hub.server import build_server  # the MCP SDK loads only for `serve`

    data_root = (data_root or DATA_ROOT).absolute()
    inputs = inputs or data_root / "my-inputs"
    inputs.mkdir(parents=True, exist_ok=True)
    build_server(BUILT_IN, data_root, inputs).run("stdio")
