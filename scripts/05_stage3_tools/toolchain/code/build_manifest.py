#!/usr/bin/env python3

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "SHA256SUMS"


def files() -> list[Path]:
    root_files = [ROOT / name for name in (".gitignore", "README.md", "requirements.txt")]
    root_files.extend(path for path in ROOT.glob("LICENSE*") if path.is_file())
    inputs = (
        path
        for directory in ("code", "data", "docs", "model")
        for path in (ROOT / directory).rglob("*")
        if path.is_file()
        and not path.name.startswith(".")
        and "__pycache__" not in path.parts
        and not path.name.endswith(".pyc")
    )
    return sorted([*root_files, *inputs], key=lambda path: path.relative_to(ROOT).as_posix())


def render() -> str:
    lines = []
    for path in files():
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        lines.append(f"{digest}  ./{path.relative_to(ROOT).as_posix()}")
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify rather than overwrite the manifest")
    args = parser.parse_args()
    current = render()
    if args.check:
        if not MANIFEST.exists() or MANIFEST.read_text(encoding="utf-8") != current:
            raise SystemExit("SHA256SUMS does not match the release contents")
        print(f"Verified {len(files())} files")
    else:
        MANIFEST.write_text(current, encoding="utf-8", newline="\n")
        print(f"Wrote checksums for {len(files())} files")


if __name__ == "__main__":
    main()
