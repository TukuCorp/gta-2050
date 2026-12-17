# 0022. Docker adapters mount their own folder read-only at `/adapter`

Date: 2026-11-23

## Status

Accepted

## Context

Docker adapters such as PACTA (#111) and TRISK (#112) share one pinned runtime image (`ghcr.io/tukucorp/gta-r-engines`, ADR 0021) that provides R and its pinned packages, but each adapter still has its own entrypoint script (for example `run.R`) in its adapter folder. Previously `hub/runner.py` (`docker_argv`) mounted only the run folder (`/run`) and staged inputs (`/inputs`), so a Docker adapter's own scripts could not reach the container.

Baking adapter code into the shared Docker image was considered and rejected: every adapter edit would require an image rebuild and a new `@sha256:` digest, and the adapter's code would exist in two places (inside the image and in the adapter folder hashed by the hub).

## Decision

- `hub/runner.py` (`docker_argv`) adds one read-only bind mount for the adapter's own folder: `type=bind,source=<adapter folder>,target=/adapter,readonly`.
- The existing comma check in `docker_argv` covers this mount alongside `/run` and `/inputs`.
- No other Docker flags are added; network isolation, read-only root, dropped capabilities, non-root user, secret passing, and the `--` separator before the image stay unchanged (`spec/README.md`, threat model T12).
- A Docker adapter manifest can invoke its own script inside the container directly, for example `command: [Rscript, /adapter/run.R]`.

## Consequences

- Shared runtime images stay generic (engines and pinned packages only) and rebuild only when engine or package versions change.
- The adapter's `content_hash` already covers every regular file in its folder (and rejects symlinks), and the hub re-hashes a mod next to launch, so the mounted `/adapter` code is the hashed code without a second copy. The folder is mounted live, as a Python adapter's folder is imported live: a process that rewrites it between that re-hash and `docker run` could run unhashed code, but such a process can already write the hub's own files.
- Because `/adapter` is mounted read-only, a container cannot modify its own adapter files during a run.
- `tests/conformance/test_docker_invocation.py` pins the read-only `/adapter` mount, checks it appears once with no extra flags, and verifies that an adapter folder path containing a comma is rejected.
