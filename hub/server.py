"""The hub's MCP server: the run tools, the same for every engine (spec/README.md, ADR 0003).

There is deliberately no tool that installs, enables or edits a part, runs a command or writes
outside a run folder (ADR 0006, threat model T9).
"""

from collections.abc import Callable, Generator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from hub import crate, evidence
from hub.chains import Chains
from hub.doctor import doctor as run_doctor
from hub.loader import PLAYBOOKS, Adapter, Part, View, discover_parts, discover_views
from hub.report import render_report as build_report
from hub.runner import RunError, Runner, run_type_spec
from hub.runs import InputError


@contextmanager
def _tool_errors() -> Generator[None]:
    """The hub's own errors reach the agent as tool errors, with the home path as `~`."""
    try:
        yield
    except (InputError, RunError) as exc:
        raise ToolError(evidence.without_home(str(exc))) from exc


class Hub:
    def __init__(self, adapters_folder: Path, data_root: Path, inputs_folder: Path) -> None:
        self.adapters, stubs = discover_parts(data_root, adapters_folder)
        self.views, unloaded = discover_views(data_root)
        self.stubs = [
            stub | {"reason": evidence.without_home(stub["reason"])} for stub in stubs + unloaded
        ]
        self.runner = Runner(data_root, inputs_folder)
        self.chains = Chains(self.runner, self.adapter)

    def adapter(self, name: str) -> Adapter:
        if name not in self.adapters:
            raise InputError(f"there is no adapter {name}; list_parts shows the ones found")
        return self.adapters[name]

    def view(self, name: str) -> View:
        if name not in self.views:
            raise InputError(f"there is no report view {name}; list_parts shows the ones found")
        return self.views[name]


def _wrapped(kind: str, part: Part) -> dict[str, Any]:
    about = {key: part.manifest[key] for key in ("name", "description")}
    return about | {"kind": kind, "origin": part.origin, "status": "wrapped"}


def _playbook(text: str) -> Callable[[], str]:
    def prompt() -> str:
        return text

    return prompt


def build_server(adapters_folder: Path, data_root: Path, inputs_folder: Path) -> MCPServer:
    hub = Hub(adapters_folder, data_root, inputs_folder)
    server = MCPServer("gta", version=evidence.version())

    # Only the hub's own playbooks: a mod cannot add a prompt (ADR 0005, T9).
    for path in sorted(PLAYBOOKS.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        lines = text.splitlines()
        title = lines[0].removeprefix("# ") if lines else path.stem
        server.prompt(name=path.stem, description=title)(_playbook(text))

    @server.tool()
    def list_parts() -> dict[str, Any]:
        """Every part found: its name, kind, built-in or mod, wrap status and run types.
        Stubs are parts that did not load, with the reason."""
        parts = [
            _wrapped("adapter", adapter)
            | {"run_types": [rt["name"] for rt in adapter.manifest["run_types"]]}
            for adapter in hub.adapters.values()
        ]
        parts += [_wrapped("report-view", view) for view in hub.views.values()]
        parts += [stub | {"status": "stub"} for stub in hub.stubs]
        return {"parts": parts}

    @server.tool()
    def describe_run_type(adapter: str, run_type: str) -> dict[str, Any]:
        """A run type's input and result schemas, timeout and the adapter's limitations.
        Read it before start_run: the inputs must match the input schema."""
        with _tool_errors():
            found = hub.adapter(adapter)
            spec = run_type_spec(found, run_type)
        return {
            "adapter": adapter,
            "run_type": run_type,
            "description": spec["description"],
            "input_schema": found.schemas[spec["input_schema"]],
            "result_schema": found.schemas[spec["result_schema"]],
            "timeout_seconds": spec["timeout_seconds"],
            "limitations": found.manifest.get("limitations", []),
        }

    @server.tool()
    def start_run(
        adapter: str,
        run_type: str,
        inputs: dict[str, Any],
        derived_from: list[str] | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Start a run in the background and return its run id. The inputs are checked against
        the input schema first. A file input is a path in the user's inputs folder, or
        `run_<id>/<file>` for an earlier run's raw result. `derived_from` names earlier runs this
        one builds on. A repeated idempotency key returns the original run instead of a new one."""
        with _tool_errors():
            found = hub.adapter(adapter)
            run_id = hub.runner.start(found, run_type, inputs, derived_from or (), idempotency_key)
            return {"run_id": run_id, "status": hub.runner.status(run_id)}

    @server.tool()
    def run_playbook(playbook: str, inputs: list[dict[str, Any]]) -> dict[str, Any]:
        """Run a playbook's steps in their fixed order and stop at the first failure. `inputs`
        holds one object for each step, without the fields the chain sets; the prompt names them.
        Returns the first run's id: poll get_run_status until its `playbook` stops running."""
        with _tool_errors():
            run_id = hub.chains.start(playbook, inputs)
            return {"run_id": run_id, "status": hub.runner.status(run_id)}

    @server.tool()
    def get_run_status(run_id: str) -> dict[str, Any]:
        """A run's status: queued, running, succeeded or failed. `playbook`, on a run_playbook run,
        is the chain's own: running, succeeded or stopped, its run ids so far and any error."""
        with _tool_errors():
            status = {"run_id": run_id, "status": hub.runner.status(run_id)}
            return status | hub.chains.progress(run_id)

    @server.tool()
    def get_run_result(run_id: str) -> dict[str, Any]:
        """A finished run's Evidence record: its result, inputs, lineage and limitations."""
        with _tool_errors():
            return hub.runner.record(run_id)

    @server.tool()
    def doctor() -> dict[str, Any]:
        """Whether Python, Docker, each adapter's engine and each declared secret are ready,
        with a fix for each problem. Secrets are reported as set or not, never their values.
        An unset secret leaves `ok` true but is listed in `warnings`: that adapter's runs fail.
        The first call may take minutes: it builds any adapter environment not built yet."""
        return run_doctor(hub.adapters, hub.stubs, hub.runner.data_root)

    @server.tool()
    def render_report(
        run_ids: list[str], title: str, answer: str, view: str | None = None
    ) -> dict[str, str]:
        """Write one offline HTML report from finished runs and everything in their lineage, and
        return its path and that of the Process Run Crate beside it. `title` is the question (up
        to 200 characters) and `answer` your conclusion (up to 4,000), both plain text; the
        report shows the answer as yours. `view` names an installed report-view mod to add its own
        drawing of the runs; leave it out unless the user asks for one."""
        with _tool_errors():
            drawn_by = hub.view(view) if view else None
            path = build_report(run_ids, title, answer, hub.runner.data_root, drawn_by)
        return {"path": str(path), "crate": str(crate.folder(path))}

    return server
