# AI policy

## How gta is built

gta's code is written by AI agents. Claude Code (Opus 5.5) plans, reviews and merges. Codex CLI workers (default model `deepseek-v4.1-flash`, through opencode-go) write code to a brief. Each commit records the agent and model that helped, in an `Assisted-by:` trailer.

A named human is accountable: **Tung Ho**, the maintainer, answers for everything in this repository. Tung signs off the first public commit and merges every change to `hub/`, `spec/` or the Evidence schema. Agents merge the rest once their review and all checks pass.

v0.1 has no independent human code review: `hub/`, `spec/` and the Evidence schema were reviewed by agents only, so they may share blind spots. A human technical review will be reconsidered for v0.2.

Agents never add a `Signed-off-by` line. Only a human can certify the [Developer Certificate of Origin](https://developercertificate.org).

## Outside contributors

- Disclose any AI help in your issue or contribution.
- Don't open pull requests from autonomous agents.
- Don't send AI-written replies to maintainers.
- A fabricated security report leads to a ban.

## Limitations and intended use

gta's outputs are model estimates. They are not investment, financial or engineering advice. They depend on upstream engines and on your inputs, and must be validated before any decision.
