"""Print the unique, sorted Docker image digests declared by adapters/*/adapter.yaml."""

import sys
from pathlib import Path
from typing import Any, cast

import yaml


def docker_images(adapters_root: Path) -> list[str]:
    """Return unique sorted `runtime.image` strings for all Docker adapters under adapters_root."""
    images: set[str] = set()
    for path in sorted(adapters_root.glob("*/adapter.yaml")):
        doc: Any = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(doc, dict):
            continue
        runtime: Any = cast(dict[str, Any], doc).get("runtime")
        if not isinstance(runtime, dict):
            continue
        runtime_map = cast(dict[str, Any], runtime)
        if runtime_map.get("kind") != "docker":
            continue
        image: Any = runtime_map.get("image")
        if not isinstance(image, str) or not image.strip():
            raise ValueError(f"{path}: docker adapter missing runtime.image")
        images.add(image.strip())
    return sorted(images)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    root = Path(args[0]) if args else Path("adapters")
    for image in docker_images(root):
        print(image)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
