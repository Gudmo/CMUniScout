"""Build CMUniScout as a standalone Windows executable using PyInstaller."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def main() -> int:
    root = Path(__file__).resolve().parent
    static_src = root / "cmuniscout" / "static"
    entry = root / "cmuniscout_app.py"
    separator = ";" if sys.platform.startswith("win") else ":"
    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name",
        "CMUniScout",
        "--add-data",
        f"{static_src}{separator}cmuniscout/static",
        str(entry),
    ]
    print("Running:", " ".join(command))
    return subprocess.call(command, cwd=root)


if __name__ == "__main__":
    raise SystemExit(main())
