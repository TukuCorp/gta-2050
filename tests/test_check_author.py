import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "check_author.py"


def check(email: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "GIT_AUTHOR_NAME": "Test Author", "GIT_AUTHOR_EMAIL": email}
    return subprocess.run(
        [sys.executable, str(SCRIPT)],
        check=False,
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
    )


def test_github_noreply_author_passes() -> None:
    assert check("12345+someone@users.noreply.github.com").returncode == 0


def test_any_other_author_email_is_blocked_without_echoing_it() -> None:
    result = check("someone@example-employer.com")

    assert result.returncode == 1
    assert "example-employer" not in result.stdout + result.stderr
