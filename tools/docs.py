"""Build both documentation editions and optionally preview the combined site."""

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    """Build English first so cleaning the site root cannot erase the Japanese build.

    With --serve, wait for the preview process on 127.0.0.1:8766 after both builds pass.

    Raises:
        SystemExit: Argument parsing stopped, a build failed, or the preview process
            exited. A failed build can leave a partial site. Child exit codes are preserved.
        OSError: A process could not start. Completed builds remain on disk.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serve", action="store_true", help="preview both editions on localhost")
    args = parser.parse_args()

    for language in ("en", "ja"):
        config = f"zensical.{language}.toml"
        print(f"Building {config}", flush=True)
        result = subprocess.run(
            ["zensical", "build", "--clean", "--strict", "--config-file", config], cwd=ROOT
        )
        if result.returncode:
            raise SystemExit(result.returncode)

    if args.serve:
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "http.server",
                "8766",
                "--bind",
                "127.0.0.1",
                "--directory",
                "site",
            ],
            cwd=ROOT,
        )
        raise SystemExit(result.returncode)


if __name__ == "__main__":
    main()
