#!/usr/bin/env python3
"""Unpack the SI CM 01/02 .sav container format into its component blocks."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
from pathlib import Path
from typing import BinaryIO


HEADER = struct.Struct("<III")
ENTRY = struct.Struct("<II260s")
ENTRY_SIZE = ENTRY.size  # 0x10c / 268 bytes


def safe_block_name(raw_name: bytes, index: int) -> str:
    name = raw_name.split(b"\0", 1)[0].decode("latin-1", errors="replace")
    # The original format normally stores plain filenames. Enforce that here
    # so a hostile/corrupt save cannot write outside the selected directory.
    if not name or Path(name).name != name or name in {".", ".."}:
        return f"block_{index:04d}.bin"
    return name


def copy_uncompressed(stream: BinaryIO, output: BinaryIO, size: int) -> tuple[int, int]:
    remaining = size
    consumed = 0
    while remaining:
        data = stream.read(min(1024 * 1024, remaining))
        if not data:
            raise ValueError("Unexpected end of file inside an uncompressed block")
        output.write(data)
        consumed += len(data)
        remaining -= len(data)
    return consumed, size


def copy_rle(stream: BinaryIO, output: BinaryIO, decoded_size: int) -> tuple[int, int]:
    decoded = 0
    consumed = 0
    while decoded < decoded_size:
        marker_raw = stream.read(1)
        if not marker_raw:
            raise ValueError("Unexpected end of file inside an RLE block")
        consumed += 1
        marker = marker_raw[0]
        if marker <= 128:
            output.write(marker_raw)
            decoded += 1
            continue

        value = stream.read(1)
        if not value:
            raise ValueError("Truncated RLE run")
        consumed += 1
        count = marker - 128
        if decoded + count > decoded_size:
            raise ValueError("RLE run exceeds declared decoded block size")
        output.write(value * count)
        decoded += count
    return consumed, decoded


def unpack(source: Path, output_dir: Path) -> dict:
    source_size = source.stat().st_size
    with source.open("rb") as stream:
        header = stream.read(HEADER.size)
        if len(header) != HEADER.size:
            raise ValueError("File is too short to contain a CM 01/02 save header")
        save_type, version, item_count = HEADER.unpack(header)
        if save_type not in (3, 4):
            raise ValueError(f"Unsupported SI container type {save_type}; expected 3 or 4")
        if item_count > 1000:
            raise ValueError(f"Implausible item count {item_count}; maximum is 1000")

        entries = []
        for index in range(item_count):
            raw_entry = stream.read(ENTRY_SIZE)
            if len(raw_entry) != ENTRY_SIZE:
                raise ValueError("Truncated save index")
            position, decoded_size, raw_name = ENTRY.unpack(raw_entry)
            name = safe_block_name(raw_name, index)
            if position < HEADER.size + item_count * ENTRY_SIZE or position >= source_size:
                raise ValueError(f"Invalid position {position} for block {name!r}")
            entries.append((index, name, position, decoded_size))

        output_dir.mkdir(parents=True, exist_ok=True)
        manifest_entries = []
        seen_names: set[str] = set()
        for index, name, position, decoded_size in entries:
            output_name = name
            if output_name.casefold() in seen_names:
                output_name = f"{index:04d}_{name}"
            seen_names.add(output_name.casefold())
            destination = output_dir / output_name
            temporary = output_dir / f".{output_name}.tmp"
            stream.seek(position)
            digest = hashlib.sha256()
            with temporary.open("wb") as raw_output:
                class HashingWriter:
                    def write(self, data: bytes) -> int:
                        digest.update(data)
                        return raw_output.write(data)

                writer = HashingWriter()
                if save_type == 4:
                    encoded_size, actual_size = copy_rle(stream, writer, decoded_size)
                else:
                    encoded_size, actual_size = copy_uncompressed(
                        stream, writer, decoded_size
                    )
            os.replace(temporary, destination)
            manifest_entries.append(
                {
                    "index": index,
                    "name": name,
                    "output_file": output_name,
                    "source_offset": position,
                    "encoded_size_bytes": encoded_size,
                    "decoded_size_bytes": actual_size,
                    "sha256": digest.hexdigest(),
                }
            )

    manifest = {
        "source_file": source.name,
        "source_size_bytes": source_size,
        "container_type": save_type,
        "compression": "SI RLE" if save_type == 4 else "none",
        "version": version,
        "item_count": item_count,
        "index_entry_size_bytes": ENTRY_SIZE,
        "decoded_total_bytes": sum(item["decoded_size_bytes"] for item in manifest_entries),
        "blocks": manifest_entries,
    }
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Unpack a CM 01/02 .sav file")
    parser.add_argument("save", type=Path, help="Input .sav file")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("cm0102_sav_unpacked"),
        help="Output directory (default: ./cm0102_sav_unpacked)",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_arguments()
    try:
        manifest = unpack(args.save.resolve(), args.output.resolve())
    except (OSError, ValueError, struct.error) as error:
        print(f"Unpack failed: {error}", file=sys.stderr)
        return 1
    summary = {key: value for key, value in manifest.items() if key != "blocks"}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
