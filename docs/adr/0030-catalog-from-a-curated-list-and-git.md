# 0030. The catalog comes from a curated list and each project's own git repository

Date: 2026-12-22

## Status

Accepted. Answers the open source question in ADR 0028 and starts DEC-016 (#9).

## Context

DEC-016 plans a scored catalog of transition engines. Its first source, the ecosyste.ms API, is CC-BY-SA-4.0, and ADR 0028 allows only CC0, CC-BY and public-domain sources. The Q-006 calibration (`research/2026-11-14_q006-funnel-calibration.md`) also found that GitHub's licence detection misread 4 of 20 known tools, that a "more than 2 maintainers" filter drops engines gta already wraps, and that the reviewed data misses OpenDSS and TRISK.

## Decision

- Names, links and categories come from the README of the curated OpenSustain.tech list (`protontypes/open-sustainable-technology`, CC-BY-4.0), at a commit pinned in `scripts/catalog.py`. Only DEC-016's transition categories are kept.
- Last commit, number of authors in 12 months and the licence come from a shallow clone of each project's own repository. This works on any git host and needs no API key. Author emails are counted in memory and never written.
- The licence is read from the licence file. When the script cannot name it, or two files disagree, the entry says `review`. Nothing is filtered out for its licence or its number of authors.
- A person judges the other four parts of the score in `catalog/scores.yaml`, which is also the seed list for engines the outside list misses. An entry has a score only when all six parts are known.
- Wrap status is computed from `adapters/`, `tests/golden/` and `playbooks/`. Nobody types it.
- The result is one table, `catalog/catalog.csv`. One file per tool would be about a thousand files that one script writes.

## Consequences

- A rebuild takes minutes, not an API quota, and its diff shows what changed upstream.
- Most entries have no score until a person judges them, so the catalog is a list first and a ranking second.
- A project that moves keeps its row through `was` in `scores.yaml` only if it is scored; for the others the outside list has to follow the move.
- The monthly job that opens the rebuild as a pull request is still to come (#9). It also has to move the pinned commit.
