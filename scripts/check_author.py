"""Fail unless the commit author uses a GitHub noreply email (DEC-026).

A work or personal address in history would tie gta to an employer or expose
the author. The address is never printed, so it stays out of logs.
"""

import re
import subprocess
import sys

NOREPLY = re.compile(r"<[^<>@\s]+@users\.noreply\.github\.com>")


def main() -> int:
    ident = subprocess.run(
        ["git", "var", "GIT_AUTHOR_IDENT"], check=True, capture_output=True, text=True
    ).stdout
    if NOREPLY.search(ident):
        return 0
    print(
        "commit author email must be your GitHub noreply address "
        "(git config user.email <id>+<login>@users.noreply.github.com)",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
