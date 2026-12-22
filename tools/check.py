"""Run the repository checks in order and stop at the first failure."""

import os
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
    (sys.executable, "-m", "pytest"),
)


def main() -> None:
    """Run the checks without regenerating artifacts so CI can detect stale files.

    Print each command before running it in the repository root. Stop at the first failure.

    Raises:
        OSError: A command could not start.
        SystemExit: A check failed. Its exit status is passed to the caller.
    """
    # Local options such as --lf can skip the only test that runs zproduct-validate.
    environment = os.environ.copy()
    environment.pop("PYTEST_ADDOPTS", None)
    for command in CHECKS:
        print(f"+ {' '.join(command)}", flush=True)
        result = subprocess.run(command, cwd=ROOT, env=environment)
        if result.returncode:
            raise SystemExit(result.returncode)


if __name__ == "__main__":
    main()
