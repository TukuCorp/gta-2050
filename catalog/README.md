# Catalog

The transition engines gta knows about, whether or not they have an adapter (#9, ADR 0030).

- `catalog.csv`: one row per tool, scored tools first. `scripts/catalog.py` writes it; do not edit it by hand.
- `scores.yaml`: the parts of the score a person judges, and engines the outside list misses.
- `list-commit.txt`: the commit of the outside list the catalog was built from.

Rebuild with `python -X utf8 scripts/catalog.py`. Add `--latest` to move to the outside list's newest commit.

`.github/workflows/catalog.yml` does that on the 2nd of each month. It pushes a branch and opens an issue with the wrap candidates and a link; a maintainer opens the pull request from that link, so the usual checks run (ADR 0032).

## Columns

| Column | What |
|---|---|
| `status` | `listed`: no adapter. `wrapped`: a built-in adapter runs it. `certified`: that adapter is golden-tested and a playbook uses it |
| `adapter` | the folder in `adapters/` |
| `score` | 0 to 12, or empty while any part is unknown |
| `licence` | SPDX id read from the project's licence file. `review` means a person has to read it |
| `last_commit`, `authors_12_months` | from the project's git history. Empty when the repository could not be cloned |

## Score

Six parts, 0 to 2 each (DEC-016). 10 or more makes a tool a candidate for wrapping.

| Part | 2 | 1 | 0 | Judged by |
|---|---|---|---|---|
| Alive | a commit in 12 months, more than 2 authors | a commit in 12 months, 1 or 2 authors | no commit in 12 months | script |
| Licence | permissive | copyleft | | script |
| Interface | CLI, library or API | partial | graphical only | person |
| Synthetic data | runs on open synthetic data | partly | needs closed data | person |
| Flagship fit | core to a flagship | related | none | person |
| Cost to run | free and local | needs Docker, a key or a heavy solver | needs a paid licence | person |

A score says how well a tool suits wrapping, not how good the tool is.

## Source and licence

Names, links and categories are adapted from [OpenSustain.tech](https://opensustain.tech) ([list](https://github.com/protontypes/open-sustainable-technology) at the commit in `list-commit.txt`), by its contributors, under [CC-BY-4.0](https://creativecommons.org/licenses/by/4.0/). gta kept only the transition categories and added the other columns.
