# 0035. Run a playbook as a fixed chain through one MCP tool

Date: 2026-12-24

## Status

Accepted. Builds on ADR 0028, which permits it, and ADR 0014. Amends ADR 0005: the hub can now run a playbook's steps in order, from a file beside the playbook (#24).

## Context

The agent chains a playbook by reading its text (ADR 0005). Two agents can pass on different values: a rounded price, another analysis period, a cost worked out from the wrong rate. The report then shows a method the playbook did not describe.

## Decision

- `run_playbook(playbook, inputs)` runs a built-in playbook's steps in their fixed order, waits for each and stops at the first failure. `inputs` holds one object for each step.
- `playbooks/<name>.chain.json` lists the steps. A step names its adapter and run type, its `fixed` inputs, and its `from_previous` inputs. Each of those takes the previous run's raw result file or one field of its result. There are no branches, loops, expressions or retries.
- The agent cannot supply a field the chain sets, change the order or skip a step.
- Every step's inputs are checked before the first run starts, so a wrong file name for step 2 does not cost a finished step 1. What a step takes from the run before is checked when that step starts. A later step reads its files again when it starts, so an edit made meanwhile counts; its Evidence hashes the bytes it used.
- The tool returns the first run's id at once. `get_run_status` on any run of the chain adds `playbook`: the chain's status, its step, its run ids so far, and the error that stopped it.
- Each step is an ordinary run with its own Evidence and lineage. The Evidence schema does not change, and the agent still renders the report and writes its answer.
- Only the hub's own playbooks have chains. A mod cannot add one (T9), and the hub code names no engine.
- The `reopt-api` result gains `pv_installed_cost` and `analysis_years`, so the next step copies them instead of working them out.

Alternatives not taken: reading the steps from the playbook's text, which would make its wording a contract; expressions in the chain file, which lead to a workflow engine; one call that waits for the whole chain, which outlasts MCP clients' time limits.

## Consequences

- The same inputs give the same runs in the same order, whichever agent asks.
- The text and the chain file both state the order. `tests/test_playbooks.py` fails when they differ.
- A chain lives in the server process, like a run's progress (ADR 0014). If the server stops, finished runs keep their Evidence, and the chain has to be started again.
- `run_playbook` takes no idempotency key, so calling it twice starts two chains.
- The Evidence does not record that a run was part of a chain. Recording it needs a schema change, which waits for an outside reviewer (ADR 0028).
- The hub stays within ADR 0034's budget of about 2,200 lines, with almost nothing left. The next hub feature needs a deletion or a new budget ADR.
