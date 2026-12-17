# Security policy

## Reporting a vulnerability

Report privately through this repository's **Security** tab ("Report a vulnerability"). Please don't open a public issue.

gta has one maintainer and offers best-effort handling, with no response-time guarantee. Fabricated or unverified AI-generated reports lead to a ban (see [AI_POLICY.md](AI_POLICY.md)).

## Supported versions

Only the latest release gets security fixes.

## Mods are trusted code

gta does not sandbox mods. A mod runs with your user permissions and can read your local files and your API keys, including your NLR API key. Install only mods you trust, and read a mod's code first.

The mod stamp shows which custom mods ran to produce a result. It is an audit record and does not make a mod safe.

## What gta protects against

The controls are designed for bad input and bad engine output, such as path escapes, argument injection and unescaped text in reports. Mods are never installed or enabled through an MCP tool, so text returned by an engine or a connected server can't trigger an install.

gta outputs are model estimates. See the limitations note in [AI_POLICY.md](AI_POLICY.md).
