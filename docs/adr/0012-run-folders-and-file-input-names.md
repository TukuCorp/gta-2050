# 0012. Run folders, staged inputs and adapter environments

Date: 2026-11-19

## Status

Accepted. Fills in contract details `spec/README.md` left open; changes no schema. ADR 0013 narrows the earlier-run file rule to files that run's Evidence names.

## Context

The runner (#34) must stage file inputs, pass files from earlier runs and build each Python adapter's environment. The spec said that file inputs are staged into `inputs/<name>`, that an earlier run's file "is passed by run id and file name", and that environments are "built from the adapter's lock file". None of the three was precise enough to implement or test:

- With `inputs/<name>`, re-running with an edited file of the same name would overwrite the copy an earlier run's Evidence hashes point at, or force the hub to reject the file.
- A `gta-file` input is a JSON string, so a run reference needs a string form.
- The lock file had no name, and nothing said when an environment is rebuilt.

## Decision

- Staged copies are content-addressed: `inputs/<sha256>/<name>`, read-only. The same file staged twice is one copy, and an edited file gets a new folder. The Evidence `used[].path` pattern already allows it; the examples now use it.
- An earlier run's file is the string `run_<32 hex>/<file name>`, for a file directly in that run's folder. Any other string is a path under the user's inputs folder: relative, or absolute under the folder's real (link-resolved) location. Each folder on the way and the file itself is checked for a link or junction. A user path cannot take that form by accident, because the inputs folder would need a subfolder named like a run id.
- Only top-level `gta-file` properties are staged. Nested file inputs wait for an adapter that needs one.
- A Python adapter's environment lives at `<data root>/envs/<name>`. It is built with `python -m venv` and `pip install --require-hashes --only-binary=:all: -r requirements.lock`, so no source distribution runs code at install time. It is rebuilt when the lock's hash, the adapter folder or the hub's Python version changes. The adapter folder reaches `sys.path` through a `.pth` file (ADR 0011). When the lock file is empty, the environment is built without pip (2026-12-25).
- Rejected inputs raise before any run folder exists. Once a run folder exists, every outcome is a run with a status: a timeout, a crash or unreadable stdout is a failed run with the reason.

## Consequences

- A conformance fixture adapter (`tests/conformance/fixtures/echo`, standard library only, an empty lock) reports what the hub gave it, so T1, T2 and T13 are tested on a real launch.
- File names are limited to letters, digits, `.`, `_` and `-`. Users must rename other files before staging them.
- Two runs that build the same environment at once are not yet serialized. The background runs of #35 must take a lock.
