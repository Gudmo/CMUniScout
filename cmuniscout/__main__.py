from __future__ import annotations

import argparse
import json
from pathlib import Path

from .importers import import_save
from .server import serve


def main() -> int:
    parser = argparse.ArgumentParser(prog="cmuniscout")
    commands = parser.add_subparsers(dest="command", required=True)
    importer = commands.add_parser("import", help="Import a CM or Boss save")
    importer.add_argument("save", type=Path)
    importer.add_argument("--output", type=Path, required=True)
    server = commands.add_parser("serve", help="Start the local scouting interface")
    server.add_argument("database", type=Path, nargs="?", help="Optional cache; omit to start without a save")
    server.add_argument("--host", default="127.0.0.1")
    server.add_argument("--port", type=int, default=8765)
    server.add_argument("--open-browser", action="store_true")
    server.add_argument("--app-window", action="store_true", help="Open in a standalone desktop app window")
    args = parser.parse_args()
    if args.command == "import":
        print(json.dumps(import_save(args.save, args.output), ensure_ascii=False, indent=2))
    else:
        serve(args.database, args.host, args.port, open_browser=args.open_browser, app_window=args.app_window)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
