# 0017. Mods live in the data root and load only after a recorded conformance pass

Date: 2026-11-21

## Status

Accepted. Amends ADR 0014's wrap-status decision for mods; built-ins keep it. Adds the mods folder, the example-input convention and the conformance check to `spec/README.md`. It changes no schema and adds no tool.

## Context

DEC-025 lets users add mods that load through the same path as built-ins, and the creator loop has the user's own agent write a mod folder and run `gta check <folder>`, which must pass before a human installs it. Until now the hub loaded only its own `adapters/` folder, `gta check` ran only the load gate, and ADR 0014 listed every loaded adapter as `wrapped` because CI checks the built-ins. Nothing said where a mod is installed, what the conformance check runs, or how the hub learns that a mod passed it without running the check at every start and without an MCP tool that could enable a mod (ADR 0006, T9). Tung decided these on 2026-11-21.

## Decision

- **Where.** A mod is a folder `<data root>/mods/<name>/`. `gta serve` and `gta doctor` discover that folder after the hub's `adapters/` through the same loader; a missing `mods/` means no mods. Names are compared by manifest `name` across both folders, so a built-in always wins a clash and the clashing mod is listed as a stub. Every adapter outside `adapters/` has origin `mod` (ADR 0013), so mods get the mod stamp (ADR 0009).
- **Example inputs.** For the conformance check, a folder holds one example input per run type at `examples/<run_type>.input.json`. The files are part of the content hash. A `gta-file` value in an example names a file in that same `examples/` folder. An input that would normally be an earlier run's file, such as REopt output for PySAM, takes a copy of such a file there, so each example runs alone with no lineage.
- **The conformance check** is `gta check <folder>`: the load gate, then each run type's example run end to end through the hub's runner in a scratch data root, with the folder's `examples/` as the inputs folder. Each run must succeed, which already means its output passed the run-output schema and its `normalized_result` passed the run type's result schema. The scratch data root sits under the system temp folder and is deleted afterwards, pass or fail, so the adapter's environment is built again on its first real run.
- **The recorded pass.** When every run type passes and the folder still has the hash it was loaded with, `gta check` writes `<data root>/checks/<content hash>.json` naming the adapter, its version and when it passed. A failure prints the run type and the reason and writes nothing. `gta check` takes `--data-root` like `serve` and `doctor`, and must be given the same one. The pass belongs to the bytes, not the path, so a draft checked anywhere stays checked once copied into `mods/`.
- **Wrap status.** At start, a loaded mod whose content hash has a recorded pass is `wrapped` and can run. Any other mod, including one edited since its pass, is a `stub` that cannot run, and its reason says to run `gta check`. Because a mod can also be edited while the server runs, the hub hashes a mod's folder again before each of its runs and refuses the run if it changed. Built-ins stay `wrapped` when they load (ADR 0014), and need no example inputs.
- **Approval.** No MCP tool runs the check, writes `checks/` or writes `mods/`. A pass records that the folder ran its own examples; it is not an approval. The approval is a person copying the folder into `mods/`, outside MCP. Uninstalling is deleting the folder.

## Consequences

- Adding a mod changes no hub code and no configuration: copy a checked folder into `mods/` and restart the MCP server.
- Hub start stays fast: it hashes each mod folder, which the loader already does, and looks for one file.
- Anyone who can write to the data root can record a pass by hand, and the user's own agent, if it has a shell, can check and install a mod with no human step. Accepted: such an agent can already edit any file the user can, and mods are trusted code (ADR 0006). The controls stop text arriving through MCP from installing a mod (T9); they do not police the user's shell. The pass proves the folder ran its own examples, not that it is safe.
- A mod whose examples need a secret or the network, or whose lock file needs packages from the network, can only be checked where those are available.
- Hashing a mod's folder before each run costs one read of the folder per run.
- A checked mod is built twice: once in the scratch data root and once on its first real run.
- The examples prove that each run type works on one input, not that its numbers are right. Golden tests remain the bar for `certified`, which a mod cannot reach.
