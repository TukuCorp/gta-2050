"""Run a playbook's steps in their fixed order (ADR 0035).

`playbooks/<name>.chain.json` lists the steps. A step's `fixed` inputs are constants, and its
`from_previous` inputs each take `raw_result` (the file) or `result.<field>` from the run before.
"""

import json
import threading
from collections.abc import Callable
from typing import Any

from hub.evidence import without_home
from hub.loader import PLAYBOOKS, Adapter
from hub.runner import Runner, run_type_spec
from hub.runs import InputError
from hub.staging import stage_inputs

Json = dict[str, Any]


class Chains:
    """The chains this process started; like a run's progress, they end with it (ADR 0014)."""

    def __init__(self, runner: Runner, adapter: Callable[[str], Adapter]) -> None:
        self.runner, self.adapter = runner, adapter
        self._by_run: dict[str, Json] = {}

    def start(self, name: str, inputs: list[Json]) -> str:
        """Check every step's inputs, start the first step and return its run id."""
        # Only the hub's own playbooks, found by listing: a mod cannot add a chain (T9).
        found = {p.name.removesuffix(".chain.json"): p for p in PLAYBOOKS.glob("*.chain.json")}
        if name not in found:
            raise InputError(f"there is no playbook {name}; the playbooks are {', '.join(found)}")
        steps: list[Json] = json.loads(found[name].read_text(encoding="utf-8"))
        if len(inputs) != len(steps):
            raise InputError(f"{name} takes {len(steps)} inputs, one object for each step")
        todo = list(zip(steps, inputs, strict=True))
        for number, (step, given) in enumerate(todo, 1):
            try:
                self._check(step, given)
            except InputError as exc:
                raise InputError(f"step {number}: {exc}") from exc
        chain: Json = dict(name=name, status="running", step=1, steps=len(steps), run_ids=[])
        self._start(chain, *todo[0])
        threading.Thread(target=self._follow, args=(chain, todo[1:]), daemon=True).start()
        return chain["run_ids"][0]

    def progress(self, run_id: str) -> Json:
        """The chain a run belongs to, in one copy because its thread writes it; else nothing."""
        chain = self._by_run.get(run_id)
        return {"playbook": dict(chain)} if chain else {}

    def _check(self, step: Json, given: Json) -> None:
        """Before any run: the step's input schema, with any value for what the run before gives."""
        adapter = self.adapter(step["adapter"])
        own: Json = step.get("fixed", {}) | step.get("from_previous", {})
        if clash := sorted(own.keys() & given.keys()):
            raise InputError(f"the chain sets {', '.join(clash)}")
        schema = adapter.schemas[run_type_spec(adapter, step["run_type"])["input_schema"]]
        later = dict.fromkeys(step.get("from_previous", {}), Json())
        schema = schema | {"properties": schema["properties"] | later}
        stage_inputs(schema, given | own, self.runner.data_root, self.runner.inputs_folder)

    def _start(self, chain: Json, step: Json, given: Json) -> None:
        inputs, before = given | step.get("fixed", {}), chain["run_ids"][-1:]
        for previous in before:
            entity = self.runner.record(previous)["entity"]
            values = {f"result.{k}": v for k, v in entity["normalized_result"].items()}
            values["raw_result"] = f"{previous}/{entity['raw_result']['path']}"
            inputs |= {k: values[source] for k, source in step.get("from_previous", {}).items()}
        run_id = self.runner.start(self.adapter(step["adapter"]), step["run_type"], inputs, before)
        self._by_run[run_id] = chain  # before run_ids shows the id, so a poll finds the chain
        chain["run_ids"] = [*chain["run_ids"], run_id]  # a new list, so progress's copy holds still

    def _follow(self, chain: Json, later: list[tuple[Json, Json]]) -> None:
        try:
            for step in [None, *later]:
                if step:
                    chain["step"] += 1
                    self._start(chain, *step)
                activity = self.runner.wait(chain["run_ids"][-1]).evidence["activity"]
                if activity["status"] != "succeeded":
                    raise InputError(activity["error"])
            chain["status"] = "succeeded"
        except Exception as exc:  # nobody waits on this thread, so the chain says why it stopped
            chain |= {"error": without_home(f"step {chain['step']}: {exc}"), "status": "stopped"}
