"""Run the repository checks in order and stop at the first failure."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKS = (
    ("ruff", "check", "."),
    ("ruff", "format", "--check", "."),
    (sys.executable, "tools/format_json.py", "--check"),
    ("reuse", "--no-multiprocessing", "lint"),
    ("mypy",),
    ("pytest",),
    ("zproduct-validate",),
)


def main() -> None:
    """Keep validation read-only so CI detects stale committed artifacts."""
    for command in CHECKS:
        print(f"+ {' '.join(command)}", flush=True)
        result = subprocess.run(command, cwd=ROOT)
        if result.returncode:
            raise SystemExit(result.returncode)


if __name__ == "__main__":
    main()
