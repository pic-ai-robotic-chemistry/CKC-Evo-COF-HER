#!/usr/bin/env python3
"""Run HER classification, mechanism screening, and validation"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


CODE = Path(__file__).resolve().parent


def main() -> None:
    for script in ("prepare_inputs.py", "score_her.py", "apply_toolchain.py", "validate_release.py"):
        print(f"\n== {script} ==", flush=True)
        subprocess.run([sys.executable, str(CODE / script)], check=True)


if __name__ == "__main__":
    main()
