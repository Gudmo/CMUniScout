from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from .model import ATTRIBUTE_NAMES, PERSONALITY_NAMES, POSITION_NAMES, STAFF_ATTRIBUTE_NAMES
from .search_data import SEARCH_COLUMNS


CORE_COLUMNS = (
    "source_id", "name", "first_name", "second_name", "common_name",
    "club_id", "club", "nation_id", "nation", "birth_year", "age", "job",
    "position", "current_ability", "potential_ability", "wage", "market_value",
    "squad_number", "morale", "home_reputation", "current_reputation",
    "world_reputation", "club_reputation", "international_caps",
    "international_goals", "joined_year", "contract_end_year",
    "division_id", "division", "sale_value", "scout_rating", "scout_role",
    "scout_gk", "scout_d", "scout_dm", "scout_m", "scout_am", "scout_w", "scout_a",
    "potential_scout_rating", "potential_scout_gk", "potential_scout_d",
    "potential_scout_dm", "potential_scout_m", "potential_scout_am",
    "potential_scout_w", "potential_scout_a",
    "contract_type", "is_free_agent", "is_regen", "regen_source_id", "regen_source_name",
)


class ClosingConnection(sqlite3.Connection):
    def __exit__(self, exc_type, exc_value, traceback):
        result = super().__exit__(exc_type, exc_value, traceback)
        self.close()
        return result


def connect(path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(path, factory=ClosingConnection)
    connection.row_factory = sqlite3.Row
    return connection


def initialise(connection: sqlite3.Connection) -> None:
    attribute_sql = ",\n".join(f'"{name}" INTEGER' for name in ATTRIBUTE_NAMES)
    personality_sql = ",\n".join(f'"{name}" INTEGER' for name in PERSONALITY_NAMES)
    position_sql = ",\n".join(f'"pos_{name}" INTEGER' for name in POSITION_NAMES)
    search_sql = ",\n".join(f'"{name}" {kind}' for name, kind in SEARCH_COLUMNS.items())
    connection.executescript(
        f"""
        PRAGMA journal_mode = WAL;
        PRAGMA synchronous = NORMAL;
        CREATE TABLE metadata (key TEXT PRIMARY KEY, value_json TEXT NOT NULL);
        CREATE TABLE players (
            id INTEGER PRIMARY KEY,
            source_id INTEGER,
            name TEXT NOT NULL,
            first_name TEXT,
            second_name TEXT,
            common_name TEXT,
            club_id INTEGER,
            club TEXT,
            nation_id INTEGER,
            nation TEXT,
            birth_year INTEGER,
            age INTEGER,
            job TEXT,
            position TEXT,
            current_ability INTEGER,
            potential_ability INTEGER,
            wage INTEGER,
            market_value INTEGER,
            squad_number INTEGER,
            morale INTEGER,
            home_reputation INTEGER,
            current_reputation INTEGER,
            world_reputation INTEGER,
            club_reputation INTEGER,
            international_caps INTEGER,
            international_goals INTEGER,
            joined_year INTEGER,
            contract_end_year INTEGER,
            division_id INTEGER,
            division TEXT,
            sale_value INTEGER,
            scout_rating REAL,
            scout_role TEXT,
            scout_gk REAL,
            scout_d REAL,
            scout_dm REAL,
            scout_m REAL,
            scout_am REAL,
            scout_w REAL,
            scout_a REAL,
            potential_scout_rating REAL,
            potential_scout_gk REAL,
            potential_scout_d REAL,
            potential_scout_dm REAL,
            potential_scout_m REAL,
            potential_scout_am REAL,
            potential_scout_w REAL,
            potential_scout_a REAL,
            contract_type TEXT,
            is_free_agent INTEGER,
            is_regen INTEGER,
            regen_source_id INTEGER,
            regen_source_name TEXT,
            {search_sql},
            {attribute_sql},
            {personality_sql},
            {position_sql}
        );
        CREATE TABLE staff (
            id INTEGER PRIMARY KEY,
            job_rating REAL,
            job_rating_role TEXT,
            is_retired INTEGER,
            national_team TEXT,
            national_job TEXT,
            is_unemployed INTEGER,
            division_id INTEGER,
            source_id INTEGER,
            name TEXT NOT NULL,
            club_id INTEGER,
            club TEXT,
            division TEXT,
            nation_id INTEGER,
            nation TEXT,
            second_nation TEXT,
            nation_region TEXT,
            second_nation_region TEXT,
            based_nation TEXT,
            based_region TEXT,
            age INTEGER,
            job TEXT,
            current_ability INTEGER,
            potential_ability INTEGER,
            wage INTEGER,
            home_reputation INTEGER,
            current_reputation INTEGER,
            world_reputation INTEGER,
            {personality_sql},
            {','.join(f'"{name}" INTEGER' for name in STAFF_ATTRIBUTE_NAMES)}
        );
        CREATE TABLE clubs (
            id INTEGER PRIMARY KEY,
            source_id INTEGER,
            name TEXT NOT NULL,
            short_name TEXT,
            nation_id INTEGER,
            nation TEXT,
            division_id INTEGER,
            division TEXT,
            last_division TEXT,
            last_position INTEGER,
            reputation INTEGER,
            status TEXT,
            training INTEGER,
            plc INTEGER,
            stadium_name TEXT,
            stadium_capacity INTEGER,
            stadium_seating INTEGER,
            stadium_expansion INTEGER,
            stadium_covered INTEGER,
            stadium_undersoil_heating INTEGER,
            own_stadium INTEGER,
            reserve_stadium TEXT,
            avg_attendance INTEGER,
            min_attendance INTEGER,
            max_attendance INTEGER,
            cash INTEGER,
            balance INTEGER,
            season_start_balance INTEGER,
            transfer_budget INTEGER,
            transfer_spend INTEGER,
            wage_bill INTEGER,
            top_wage INTEGER,
            wage_ceiling INTEGER,
            instalments INTEGER,
            tickets_sold INTEGER,
            board_confidence INTEGER,
            supporters_confidence INTEGER,
            players_confidence INTEGER,
            staff_confidence INTEGER,
            chairman TEXT,
            manager TEXT,
            assistant_manager TEXT,
            rivals TEXT,
            favourite_staff TEXT,
            disliked_staff TEXT
        );
        """
    )


def insert_metadata(connection: sqlite3.Connection, metadata: dict) -> None:
    connection.executemany(
        "INSERT INTO metadata(key, value_json) VALUES (?, ?)",
        [(key, json.dumps(value, ensure_ascii=False)) for key, value in metadata.items()],
    )


def insert_players(connection: sqlite3.Connection, rows: list[dict]) -> None:
    columns = list(CORE_COLUMNS) + list(SEARCH_COLUMNS) + list(ATTRIBUTE_NAMES) + list(PERSONALITY_NAMES) + [f"pos_{name}" for name in POSITION_NAMES]
    placeholders = ",".join("?" for _ in columns)
    names = ",".join(f'"{name}"' for name in columns)
    connection.executemany(
        f"INSERT INTO players({names}) VALUES ({placeholders})",
        [[row.get(column) for column in columns] for row in rows],
    )


def insert_staff(connection: sqlite3.Connection, rows: list[dict]) -> None:
    from .staff_ratings import job_rating
    from .staff_employment import employment_fields
    rows = [{**row, **employment_fields(row.get("club_id"), row.get("national_job"), row.get("national_team", "")), **job_rating(row)} for row in rows]
    columns = ["source_id", "name", "club_id", "club", "division", "nation_id", "nation", "second_nation", "nation_region", "second_nation_region", "based_nation", "based_region", "age", "job", "current_ability", "potential_ability", "wage", "home_reputation", "current_reputation", "world_reputation", *PERSONALITY_NAMES, *STAFF_ATTRIBUTE_NAMES]
    columns += ["job_rating", "job_rating_role", "is_retired", "national_team", "national_job", "is_unemployed", "division_id"]
    placeholders = ",".join("?" for _ in columns)
    names = ",".join(f'"{name}"' for name in columns)
    connection.executemany(
        f"INSERT INTO staff({names}) VALUES ({placeholders})",
        [[row.get(column) for column in columns] for row in rows],
    )


CLUB_COLUMNS = (
    "source_id", "name", "short_name", "nation_id", "nation",
    "division_id", "division", "last_division", "last_position",
    "reputation", "status", "training", "plc",
    "stadium_name", "stadium_capacity", "stadium_seating", "stadium_expansion",
    "stadium_covered", "stadium_undersoil_heating", "own_stadium", "reserve_stadium",
    "avg_attendance", "min_attendance", "max_attendance",
    "cash", "balance", "season_start_balance", "transfer_budget", "transfer_spend",
    "wage_bill", "top_wage", "wage_ceiling", "instalments", "tickets_sold",
    "board_confidence", "supporters_confidence", "players_confidence", "staff_confidence",
    "chairman", "manager", "assistant_manager", "rivals", "favourite_staff", "disliked_staff",
)


def insert_clubs(connection: sqlite3.Connection, rows: list[dict]) -> None:
    if not rows:
        return
    placeholders = ",".join("?" for _ in CLUB_COLUMNS)
    names = ",".join(f'"{name}"' for name in CLUB_COLUMNS)
    connection.executemany(
        f"INSERT INTO clubs({names}) VALUES ({placeholders})",
        [[row.get(column) for column in CLUB_COLUMNS] for row in rows],
    )


def finish(connection: sqlite3.Connection) -> None:
    connection.executescript(
        """
        CREATE INDEX players_name_idx ON players(name COLLATE NOCASE);
        CREATE INDEX players_club_idx ON players(club COLLATE NOCASE);
        CREATE INDEX players_ca_idx ON players(current_ability);
        CREATE INDEX players_pa_idx ON players(potential_ability);
        CREATE INDEX players_position_idx ON players(position);
        CREATE INDEX players_nation_idx ON players(nation COLLATE NOCASE);
        CREATE INDEX players_division_idx ON players(division COLLATE NOCASE);
        CREATE INDEX players_contract_type_idx ON players(contract_type);
        CREATE INDEX staff_name_idx ON staff(name COLLATE NOCASE);
        CREATE INDEX staff_club_idx ON staff(club COLLATE NOCASE);
        CREATE INDEX staff_job_idx ON staff(job);
        CREATE INDEX staff_nation_idx ON staff(nation COLLATE NOCASE);
        CREATE INDEX staff_division_idx ON staff(division COLLATE NOCASE);
        CREATE INDEX clubs_name_idx ON clubs(name COLLATE NOCASE);
        ANALYZE;
        """
    )
    connection.commit()
