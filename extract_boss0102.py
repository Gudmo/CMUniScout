#!/usr/bin/env python3
"""Extract a Boss 01/02 .boss0102 save into SQLite, CSV, and metadata JSON."""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import os
import sqlite3
import sys
from pathlib import Path
from typing import Any, Iterable


CLUB_PREFIX = 'e:["clubs"]:'
PEOPLE_PREFIX = 'e:["people"]:'


def open_save(path: Path):
    with path.open("rb") as probe:
        magic = probe.read(2)
    if magic == b"\x1f\x8b":
        return gzip.open(path, "rt", encoding="utf-8-sig")
    return path.open("rt", encoding="utf-8-sig")


def load_bundle(path: Path) -> dict[str, Any]:
    with open_save(path) as stream:
        bundle = json.load(stream)
    if bundle.get("format") != "boss0102-save-bundle":
        raise ValueError(
            f"Unsupported input format: {bundle.get('format')!r}; "
            "expected 'boss0102-save-bundle'"
        )
    if not isinstance(bundle.get("blocks"), dict):
        raise ValueError("Save does not contain a valid blocks object")
    return bundle


def iter_entity_records(
    blocks: dict[str, Any], prefix: str
) -> Iterable[dict[str, Any]]:
    for block_name, block in blocks.items():
        if not block_name.startswith(prefix) or not isinstance(block, list) or len(block) < 2:
            continue
        payload = json.loads(block[1])
        if not isinstance(payload, dict):
            continue
        for record in payload.values():
            if isinstance(record, dict) and isinstance(record.get("id"), int):
                yield record


def display_name(person: dict[str, Any]) -> str:
    common = str(person.get("common") or "").strip()
    if common:
        return common
    return " ".join(
        part.strip()
        for part in (str(person.get("first") or ""), str(person.get("second") or ""))
        if part.strip()
    )


def player_fields(person: dict[str, Any]) -> tuple[int | None, int | None]:
    player = person.get("player")
    if not isinstance(player, dict):
        return None, None
    return player.get("ca"), player.get("pa")


def initialise_database(connection: sqlite3.Connection) -> None:
    connection.executescript(
        """
        PRAGMA journal_mode = OFF;
        PRAGMA synchronous = OFF;
        PRAGMA temp_store = MEMORY;

        CREATE TABLE metadata (
            key TEXT PRIMARY KEY,
            value_json TEXT NOT NULL
        );

        CREATE TABLE block_index (
            name TEXT PRIMARY KEY,
            version INTEGER,
            payload_chars INTEGER NOT NULL,
            item_count INTEGER
        );

        CREATE TABLE clubs (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            short_name TEXT,
            nation_id INTEGER,
            division_id INTEGER,
            reputation INTEGER,
            cash INTEGER,
            stadium_id INTEGER,
            squad_count INTEGER NOT NULL,
            raw_json TEXT NOT NULL
        );

        CREATE TABLE people (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            first_name TEXT,
            second_name TEXT,
            common_name TEXT,
            club_id INTEGER,
            club_name TEXT,
            nation_id INTEGER,
            second_nation_id INTEGER,
            birth_year INTEGER,
            job TEXT,
            current_ability INTEGER,
            potential_ability INTEGER,
            wage INTEGER,
            market_value INTEGER,
            raw_json TEXT NOT NULL
        );
        """
    )


def write_csvs(
    output_dir: Path,
    clubs: list[dict[str, Any]],
    people: list[dict[str, Any]],
    club_names: dict[int, str],
) -> None:
    with (output_dir / "clubs.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            ["id", "name", "short_name", "nation_id", "division_id", "reputation", "cash"]
        )
        for club in sorted(clubs, key=lambda item: item["id"]):
            writer.writerow(
                [
                    club["id"],
                    club.get("name"),
                    club.get("short"),
                    club.get("nation"),
                    club.get("division"),
                    club.get("reputation"),
                    club.get("cash"),
                ]
            )

    with (output_dir / "players.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "id",
                "name",
                "club",
                "club_id",
                "nation",
                "birth_year",
                "job",
                "current_ability",
                "potential_ability",
                "wage",
                "market_value",
            ]
        )
        for person in sorted(people, key=lambda item: item["id"]):
            if not isinstance(person.get("player"), dict):
                continue
            ca, pa = player_fields(person)
            club_id = person.get("club")
            writer.writerow(
                [
                    person["id"],
                    display_name(person),
                    club_names.get(club_id, ""),
                    club_id,
                    person.get("nation"),
                    person.get("birth_year"),
                    person.get("job"),
                    ca,
                    pa,
                    person.get("wage"),
                    person.get("value"),
                ]
            )


def extract(source: Path, output_dir: Path) -> dict[str, Any]:
    bundle = load_bundle(source)
    blocks = bundle["blocks"]
    clubs = list(iter_entity_records(blocks, CLUB_PREFIX))
    people = list(iter_entity_records(blocks, PEOPLE_PREFIX))

    # A corrupt or incompatible save should fail closed instead of silently
    # producing a plausible-looking empty database.
    if not clubs or not people:
        raise ValueError("No club or people entity blocks were found")

    club_names = {club["id"]: str(club.get("name") or "") for club in clubs}
    output_dir.mkdir(parents=True, exist_ok=True)
    database_path = output_dir / "game.sqlite"
    temporary_database = output_dir / ".game.sqlite.tmp"
    if temporary_database.exists():
        temporary_database.unlink()

    connection = sqlite3.connect(temporary_database)
    try:
        initialise_database(connection)
        top_level_metadata = {key: value for key, value in bundle.items() if key != "blocks"}
        connection.executemany(
            "INSERT INTO metadata(key, value_json) VALUES (?, ?)",
            [
                (key, json.dumps(value, ensure_ascii=False, separators=(",", ":")))
                for key, value in top_level_metadata.items()
            ],
        )

        block_rows = []
        for name, block in blocks.items():
            version = block[0] if isinstance(block, list) and block else None
            payload = block[1] if isinstance(block, list) and len(block) > 1 else ""
            item_count = None
            if name.startswith((CLUB_PREFIX, PEOPLE_PREFIX)):
                decoded = json.loads(payload)
                item_count = len(decoded) if isinstance(decoded, dict) else None
            block_rows.append((name, version, len(payload), item_count))
        connection.executemany(
            "INSERT INTO block_index(name, version, payload_chars, item_count) VALUES (?, ?, ?, ?)",
            block_rows,
        )

        connection.executemany(
            """
            INSERT INTO clubs(
                id, name, short_name, nation_id, division_id, reputation,
                cash, stadium_id, squad_count, raw_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    club["id"],
                    club.get("name") or "",
                    club.get("short"),
                    club.get("nation"),
                    club.get("division"),
                    club.get("reputation"),
                    club.get("cash"),
                    club.get("stadium"),
                    len(club.get("squad") or []),
                    json.dumps(club, ensure_ascii=False, separators=(",", ":")),
                )
                for club in clubs
            ],
        )

        people_rows = []
        for person in people:
            ca, pa = player_fields(person)
            club_id = person.get("club")
            people_rows.append(
                (
                    person["id"],
                    display_name(person),
                    person.get("first"),
                    person.get("second"),
                    person.get("common"),
                    club_id,
                    club_names.get(club_id),
                    person.get("nation"),
                    person.get("second_nation"),
                    person.get("birth_year"),
                    person.get("job"),
                    ca,
                    pa,
                    person.get("wage"),
                    person.get("value"),
                    json.dumps(person, ensure_ascii=False, separators=(",", ":")),
                )
            )
        connection.executemany(
            """
            INSERT INTO people(
                id, name, first_name, second_name, common_name, club_id,
                club_name, nation_id, second_nation_id, birth_year, job,
                current_ability, potential_ability, wage, market_value, raw_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            people_rows,
        )
        connection.executescript(
            """
            CREATE INDEX people_club_id_idx ON people(club_id);
            CREATE INDEX people_job_idx ON people(job);
            CREATE INDEX people_ca_idx ON people(current_ability);
            CREATE INDEX people_pa_idx ON people(potential_ability);
            CREATE INDEX people_name_idx ON people(name COLLATE NOCASE);
            CREATE INDEX clubs_name_idx ON clubs(name COLLATE NOCASE);
            """
        )
        connection.commit()
    finally:
        connection.close()

    os.replace(temporary_database, database_path)
    write_csvs(output_dir, clubs, people, club_names)

    # Boss 01/02 retains player data for retired players and hybrid staff jobs.
    # Count/export every person with a nested player object, matching the game's
    # effective player population rather than only job == "player".
    players = [person for person in people if isinstance(person.get("player"), dict)]
    summary = {
        "source_file": source.name,
        "source_size_bytes": source.stat().st_size,
        "format": bundle.get("format"),
        "bundle_version": bundle.get("v"),
        "game_version": bundle.get("version"),
        "created_version": bundle.get("createdVersion"),
        "save_format": bundle.get("saveFormat"),
        "title": bundle.get("title"),
        "game_date_unix_ms": bundle.get("gameDate"),
        "database": bundle.get("database"),
        "season": bundle.get("season"),
        "block_count": len(blocks),
        "club_count": len(clubs),
        "people_count": len(people),
        "player_count": len(players),
        "limitations": [
            "Binary values stored as {$b: base64} are preserved in raw_json but not decoded.",
            "Nation and position identifiers are exported as numeric IDs pending reference mapping.",
        ],
    }
    (output_dir / "metadata.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return summary


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Extract a Boss 01/02 save bundle into SQLite and CSV files."
    )
    parser.add_argument("save", type=Path, help="Input .boss0102 or decompressed JSON file")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("boss0102_extracted"),
        help="Output directory (default: ./boss0102_extracted)",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_arguments()
    try:
        summary = extract(args.save.resolve(), args.output.resolve())
    except (OSError, ValueError, json.JSONDecodeError, sqlite3.Error) as error:
        print(f"Extraction failed: {error}", file=sys.stderr)
        return 1
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
