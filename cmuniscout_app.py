"""Standalone desktop entry point for CMUniScout.exe."""
from __future__ import annotations

import sys
from pathlib import Path

from cmuniscout.__main__ import main as cli_main
from cmuniscout.server import serve


def main() -> int:
    if len(sys.argv) <= 1:
        serve(None, "127.0.0.1", 0, app_window=True)
        return 0
    if len(sys.argv) == 2 and sys.argv[1] not in {"-h", "--help", "import", "serve"}:
        candidate = Path(sys.argv[1])
        if candidate.is_file() and candidate.suffix.lower() == ".sqlite":
            serve(candidate, "127.0.0.1", 0, app_window=True)
            return 0
    return cli_main()


if __name__ == "__main__":
    raise SystemExit(main())
