# 0034. Sign a report with the user's own SSH key; the v0.4 hub budget is about 2,200 lines

Date: 2026-12-24

## Status

Accepted. Tung chose to start v0.4 on 2026-12-24 (#22). Builds on ADR 0016 and ADR 0028, and revises ADR 0029's hub budget. Closes the "Unsigned Evidence" risk accepted in ADR 0006, for reports the user signs.

## Context

Evidence shows where a number came from, but not that nobody edited it afterwards. ADR 0028 allows signing and names two questions to settle first: key management, and a public transparency log that would publish the signer's identity.

`docs/v0.2-plan.html` ties this work to a signal: an outside reviewer rejects unsigned Evidence, or repeated runs differ. Neither has happened. Tung chose on 2026-12-24 to start early, as v0.4.

The crate beside each report (ADR 0016) already holds the sha256 of the page and of every record, raw result and input behind it.

## Decision

- `gta sign <report> --key <private key>` first checks every file the crate names, and signs only if all are present and unchanged. It then signs `ro-crate-metadata.json` and writes `ro-crate-metadata.json.sig` beside it. One signature covers every file.
- `gta verify <report> [--signer <public key>]` checks the signature and each file's sha256. It fails on a changed file, a signature that does not match, or a missing signature when `--signer` is given. It lists files it could not find and says how many. Without `--signer` it prints the key's fingerprint and says it does not know whose key it is.
- The signature is made and checked by `ssh-keygen -Y`, from OpenSSH, with the namespace `gta-report`. OpenSSH ships with Windows, macOS and most Linux systems, so gta adds no dependency, and it never reads, stores or creates a private key.
- There is no transparency log. gta sends nothing anywhere.
- The Evidence schema and the crate do not change. The signature is a separate file, so an unsigned report stays valid.
- No MCP tool signs. Signing is a command the user runs.
- A crate can come from someone else, so `verify` applies the Evidence schema's path rule and refuses links before it opens a file the crate names (T2).
- The hub budget for v0.4 becomes about 2,200 lines of `hub/*.py`, enforced by `tests/test_repo_rules.py`. The hub was at 1,927 of 2,000 lines; signing takes about 170. The rest is for the fixed-chain tool that ADR 0028 permits.

Alternatives not taken: signing each Evidence record, which needs a schema change and an outside reviewer (V2-3) and leaves the page unsigned; Sigstore, which adds a dependency, an online login and a public log; GPG, which few analysts have set up.

## Consequences

- A signature says that a key signed these exact files. It does not say that the results are right, who owns the key, or when it signed: `ssh-keygen` records no trusted time.
- The reader must get the signer's public key by a route they trust. A signature holds the public key, so it can link a report to other places that key is used, such as a GitHub account.
- An agent with a shell and a key without a passphrase can run `gta sign`. A passphrase, or a key on hardware, keeps signing with the person.
- Anyone can delete a signature. A reader who expects one passes `--signer`, which fails when it is missing.
- A reader who gets only the page and its crate can check the page. Checking the records and inputs needs those files in the same layout.
