# pandapower N-1 security golden case

| File | Source | Licence |
|---|---|---|
| `buses.csv`, `lines.csv` | written by gta: a generic 110 kV grid of 7 buses and 8 lines with made-up names, loads and generic overhead-line values; not a real network and not a published test case | CC0-1.0 |
| `n1_security.input.json` | written by gta; every other input takes its schema default | CC0-1.0 |
| `n1_security.result.json` | pandapower 3.5.6 on the three files above | CC0-1.0 |

The intact grid is within its limits (0.956 pu at the lowest bus, 68 % on the busiest line). Two of the eight outages are secure, five break the 0.95 pu voltage limit, two of those also overload a line, and one cuts off the bus at the end of the only spur.

Regenerate the result only after an engine bump or a grid change, in its own PR, and say why the numbers moved.
