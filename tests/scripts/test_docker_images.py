"""Tests for scripts/docker_images.py and the CI pull step."""

import subprocess
import sys
from pathlib import Path

import pytest

from scripts.docker_images import docker_images

ROOT = Path(__file__).resolve().parents[2]
CI_WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"


def test_real_adapters_return_deduplicated_pinned_images() -> None:
    images = docker_images(ROOT / "adapters")

    assert len(images) == len(set(images))
    assert any(img.startswith("ghcr.io/tukucorp/gta-r-engines@sha256:") for img in images)


def test_parses_yaml_variants_skips_non_docker_and_deduplicates(tmp_path: Path) -> None:
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "adapter.yaml").write_text(
        'runtime:\n  kind: docker\n  image: "ghcr.io/example/two@sha256:222" # comment\n',
        encoding="utf-8",
    )
    (tmp_path / "b").mkdir()
    (tmp_path / "b" / "adapter.yaml").write_text(
        "runtime:\n  kind: docker\n  image: 'ghcr.io/example/one@sha256:111'\n",
        encoding="utf-8",
    )
    (tmp_path / "c").mkdir()
    (tmp_path / "c" / "adapter.yaml").write_text(
        "runtime:\n  kind: docker\n  image: >-\n    ghcr.io/example/one@sha256:111\n",
        encoding="utf-8",
    )
    (tmp_path / "d").mkdir()
    (tmp_path / "d" / "adapter.yaml").write_text(
        "runtime:\n  kind: python\n",
        encoding="utf-8",
    )

    assert docker_images(tmp_path) == [
        "ghcr.io/example/one@sha256:111",
        "ghcr.io/example/two@sha256:222",
    ]


def test_missing_docker_image_raises(tmp_path: Path) -> None:
    (tmp_path / "broken").mkdir()
    (tmp_path / "broken" / "adapter.yaml").write_text(
        "runtime:\n  kind: docker\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match=r"runtime\.image"):
        docker_images(tmp_path)


def test_cli_prints_one_image_per_line(tmp_path: Path) -> None:
    (tmp_path / "one").mkdir()
    (tmp_path / "one" / "adapter.yaml").write_text(
        "runtime:\n  kind: docker\n  image: ghcr.io/example/one@sha256:111\n",
        encoding="utf-8",
    )

    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "docker_images.py"), str(tmp_path)],
        capture_output=True,
        text=True,
        check=False,
    )

    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.splitlines() == ["ghcr.io/example/one@sha256:111"]


def test_ci_workflow_uses_yaml_script_not_grep() -> None:
    text = CI_WORKFLOW.read_text(encoding="utf-8")

    assert "scripts/docker_images.py" in text
    assert "grep -ho 'image:" not in text
