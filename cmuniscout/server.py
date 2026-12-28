from __future__ import annotations

import csv
import io
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from .database import connect
from .database import initialise, insert_metadata, finish
from .model import ATTRIBUTE_NAMES, PERSONALITY_NAMES, STAFF_ATTRIBUTE_NAMES
from .model import POSITION_NAMES
from .ratings import ROLE_LABELS, ROLE_WEIGHTS
from .search_data import SEARCH_COLUMNS, REGION_NAMES
from .staff_ratings import JOB_WEIGHTS, job_rating, rating_sql
from .training import recommend_training


SORTABLE = {
    "name", "club", "nation", "age", "position", "current_ability",
    "potential_ability", "wage", "market_value", "division", "scout_rating",
    "potential_scout_rating",
    "morale", "home_reputation", "current_reputation", "world_reputation",
    "club_reputation", *ATTRIBUTE_NAMES, *PERSONALITY_NAMES,
}

# Boss retains the old job after career retirement. Announced future retirement
# ('retiring') alone must not hide staff who are still working.
ACTIVE_STAFF_SQL = "COALESCE(is_retired, 0) = 0 AND LOWER(COALESCE(job, '')) NOT LIKE 'retired%'"
STAFF_SORTABLE = {"name", "club", "employer", "nation", "based_nation", "based_region", "nation_region", "age", "job", "current_ability", "potential_ability", "job_rating"}


def sort_order(params, allowed, default):
    field = params.get("sort", [default])[0]
    field = field if field in allowed else default
    direction = "ASC" if params.get("dir", ["desc"])[0].lower() == "asc" else "DESC"
    collation = " COLLATE NOCASE" if field in {"name", "club", "employer", "nation", "based_nation", "based_region", "nation_region", "division", "position", "job"} else ""
    return f'"{field}"{collation} {direction} NULLS LAST, name COLLATE NOCASE, id'


def ensure_regen_columns(database: Path) -> None:
    """Allow older caches to run, with regen status unknown until reimported."""
    with connect(database) as db:
        columns = {row[1] for row in db.execute("PRAGMA table_info(players)")}
        for name, kind in (("is_regen", "INTEGER"), ("regen_source_id", "INTEGER"), ("regen_source_name", "TEXT"), *SEARCH_COLUMNS.items()):
            if name not in columns:
                db.execute(f'ALTER TABLE players ADD COLUMN "{name}" {kind}')


def refresh_position_labels(database: Path) -> None:
    """Refresh derived labels in existing caches without reimporting the save."""
    from .model import short_position

    with connect(database) as db:
        fields = ",".join(f'"pos_{name}"' for name in POSITION_NAMES)
        updates = []
        for row in db.execute(f"SELECT id,position,{fields} FROM players"):
            position = short_position({name: row[f"pos_{name}"] or 0 for name in POSITION_NAMES})
            if position != row["position"]:
                updates.append((position, row["id"]))
        db.executemany("UPDATE players SET position=? WHERE id=?", updates)


def refresh_staff_ratings(database: Path) -> None:
    from .staff_ratings import job_rating

    with connect(database) as db:
        columns = {row[1] for row in db.execute("PRAGMA table_info(staff)")}
        for name, kind in (("job_rating", "REAL"), ("job_rating_role", "TEXT"), ("is_retired", "INTEGER"), ("national_team", "TEXT"), ("national_job", "TEXT"), ("is_unemployed", "INTEGER"), ("division_id", "INTEGER"), ("second_nation", "TEXT"), ("nation_region", "TEXT"), ("second_nation_region", "TEXT"), ("based_nation", "TEXT"), ("based_region", "TEXT")):
            if name not in columns:
                db.execute(f'ALTER TABLE staff ADD COLUMN "{name}" {kind}')
        updates = []
        for row in db.execute("SELECT * FROM staff"):
            rating = job_rating(dict(row))
            updates.append((rating["job_rating"], rating["job_rating_role"], row["id"]))
        db.executemany("UPDATE staff SET job_rating=?,job_rating_role=? WHERE id=?", updates)


def refresh_division_names(database: Path) -> None:
    """Correct legacy numeric labels; preserve existing saved/custom names."""
    from .importers import division_name
    with connect(database) as db:
        for table in ("players", "staff"):
            updates = []
            for row in db.execute(f"SELECT id,division_id,division FROM {table}"):
                label = str(row["division"] or "").strip()
                if label and not label.lstrip("-").isdigit():
                    continue
                identifier = row["division_id"] if row["division_id"] is not None else label
                resolved = division_name(identifier)
                if resolved != label:
                    updates.append((resolved, row["id"]))
            db.executemany(f"UPDATE {table} SET division=? WHERE id=?", updates)


def build_filter(params: dict[str, list[str]]) -> tuple[str, list]:
    clauses, values = [], []
    text = params.get("q", [""])[0].strip()
    if text:
        for token in text.split():
            pattern = f"%{token}%"
            clauses.append("(name LIKE ? OR first_name LIKE ? OR second_name LIKE ? OR common_name LIKE ? OR club LIKE ?)")
            values.extend([pattern, pattern, pattern, pattern, pattern])
    club = params.get("club", [""])[0].strip()
    if club:
        clauses.append("club = ?")
        values.append(club)
    nation = params.get("nation", [""])[0].strip()
    if nation:
        clauses.append("(nation = ? OR second_nation = ?)"); values.extend([nation, nation])
    region = params.get("region", [""])[0].strip()
    if region:
        clauses.append("(nation_region = ? OR second_nation_region = ?)"); values.extend([region, region])
    for field in ("division", "based_nation", "based_region", "squad_status"):
        selected = params.get(field, [""])[0].strip()
        if selected:
            clauses.append(f'"{field}" = ?')
            values.append(selected)
    position = params.get("position", [""])[0].strip()
    if position:
        clauses.append("position LIKE ?")
        values.append(f"%{position}%")
    selected_positions = [value for value in params.get("pos", []) if value in POSITION_NAMES]
    if selected_positions:
        # Repeated position requirements are deliberately conjunctive: a player
        # selected for D L + D C must satisfy Defender, Left Side, and Central.
        clauses.append("(" + " AND ".join(f'"pos_{value}" >= 15' for value in dict.fromkeys(selected_positions)) + ")")
    contract_type = params.get("contract_type", [""])[0].strip()
    if contract_type:
        clauses.append("contract_type = ?"); values.append(contract_type)
    if params.get("free_agent", [""])[0] == "1":
        clauses.append("is_free_agent = 1")
    if params.get("regen", [""])[0] == "1":
        clauses.append("is_regen = 1")
    for key, column in (("eu_national", "is_eu"), ("leaving_bosman", "leaving_bosman")):
        if params.get(key, [""])[0] == "1":
            clauses.append(f'"{column}" = 1')
    if params.get("exclude_arranged", [""])[0] == "1":
        clauses.append("transfer_arranged = 0")
    contract_status = params.get("contract_status", [""])[0]
    if contract_status in {"expired", "expiring"}:
        clauses.append(f'contract_{contract_status} = 1')
    transfer_status = params.get("transfer_status", [""])[0]
    if transfer_status == "transfer": clauses.append("transfer_listed = 1")
    elif transfer_status == "club": clauses.append("transfer_listed_by_club = 1")
    elif transfer_status == "request": clauses.append("transfer_listed_by_request = 1")
    elif transfer_status == "loan": clauses.append("loan_listed = 1")
    elif transfer_status == "unlisted": clauses.append("transfer_listed = 0 AND loan_listed = 0")
    for clause in ("non_promotion", "minimum_fee", "non_playing", "relegation"):
        selected = params.get(f"clause_{clause}", [""])[0]
        if selected in {"has", "active"}:
            clauses.append(f'"clause_{clause}" ' + ("= 2" if selected == "active" else ">= 1"))
    numeric = {
        "ca_min": ("current_ability", ">="), "ca_max": ("current_ability", "<="),
        "pa_min": ("potential_ability", ">="), "pa_max": ("potential_ability", "<="),
        "age_min": ("age", ">="), "age_max": ("age", "<="),
        "value_max": ("market_value", "<="), "wage_max": ("wage", "<="),
        "contract_end_min": ("contract_end_year", ">="),
        "contract_end_max": ("contract_end_year", "<="),
        "scout_min": ("scout_rating", ">="),
        "scout_max": ("scout_rating", "<="),
        "value_min": ("market_value", ">="), "wage_min": ("wage", ">="),
        "release_fee_min": ("release_fee", ">="), "release_fee_max": ("release_fee", "<="),
        "club_rep_min": ("club_reputation", ">="), "club_rep_max": ("club_reputation", "<="),
        "reputation_min": ("current_reputation", ">="),
        "home_rep_min": ("home_reputation", ">="),
        "home_rep_max": ("home_reputation", "<="),
        "current_rep_min": ("current_reputation", ">="),
        "current_rep_max": ("current_reputation", "<="),
        "world_rep_min": ("world_reputation", ">="),
        "world_rep_max": ("world_reputation", "<="),
    }
    for key, (column, operator) in numeric.items():
        raw = params.get(key, [""])[0]
        if raw:
            clauses.append(f'"{column}" {operator} ?')
            values.append(int(raw))
    for attribute in (*ATTRIBUTE_NAMES, *PERSONALITY_NAMES):
        for suffix, operator in (("min", ">="), ("max", "<=")):
            raw = params.get(f"attr_{attribute}_{suffix}", [""])[0]
            if raw:
                clauses.append(f'"{attribute}" {operator} ?')
                values.append(int(raw))
    return (" WHERE " + " AND ".join(clauses) if clauses else ""), values


class ScoutHandler(BaseHTTPRequestHandler):
    database_path: Path
    static_dir: Path
    cache_directory: Path | None = None
    app_window_state: dict | None = None

    def log_message(self, format, *args):
        return

    def send_bytes(self, data: bytes, content_type: str, status=HTTPStatus.OK, extra=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'")
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            # Browsers can cancel parallel page requests during reload/exit.
            pass

    def send_json(self, value, status=HTTPStatus.OK):
        self.send_bytes(json.dumps(value, ensure_ascii=False).encode(), "application/json; charset=utf-8", status)

    def do_GET(self):
        parsed = urlparse(self.path)
        try:
            if parsed.path == "/api/meta":
                with connect(self.database_path) as db:
                    metadata = {row["key"]: json.loads(row["value_json"]) for row in db.execute("SELECT * FROM metadata")}
                    clubs = [row[0] for row in db.execute("SELECT DISTINCT club FROM players WHERE club <> '' ORDER BY club COLLATE NOCASE")]
                    nations = [row[0] for row in db.execute("SELECT nation FROM players WHERE nation <> '' UNION SELECT second_nation FROM players WHERE second_nation <> '' UNION SELECT nation FROM staff WHERE nation <> '' UNION SELECT second_nation FROM staff WHERE second_nation <> '' ORDER BY 1 COLLATE NOCASE")]
                    divisions = [row[0] for row in db.execute("SELECT division FROM players WHERE division <> '' UNION SELECT division FROM staff WHERE division <> '' ORDER BY 1 COLLATE NOCASE")]
                    jobs = [row[0] for row in db.execute(f"SELECT DISTINCT job FROM staff WHERE job NOT IN ('', 'unemployed') AND {ACTIVE_STAFF_SQL} ORDER BY job")]
                    metadata["staff_employment_ready"] = not bool(db.execute("SELECT 1 FROM staff WHERE is_unemployed IS NULL LIMIT 1").fetchone())
                    metadata["regen_detection_available"] = bool(db.execute("SELECT 1 FROM players WHERE is_regen IS NOT NULL LIMIT 1").fetchone())
                    metadata["advanced_search_ready"] = bool(db.execute("SELECT 1 FROM players WHERE is_eu IS NOT NULL LIMIT 1").fetchone())
                    based_nations = [row[0] for row in db.execute("SELECT based_nation FROM players WHERE based_nation <> '' UNION SELECT based_nation FROM staff WHERE based_nation <> '' ORDER BY 1 COLLATE NOCASE")]
                    squad_statuses = [row[0] for row in db.execute("SELECT DISTINCT squad_status FROM players WHERE squad_status <> '' ORDER BY squad_status")]
                    contract_types = [row[0] for row in db.execute("SELECT DISTINCT contract_type FROM players WHERE contract_type <> '' ORDER BY contract_type")]
                    player_columns = [row[1] for row in db.execute("PRAGMA table_info(players)") if row[1] != "id"]
                    staff_columns = [row[1] for row in db.execute("PRAGMA table_info(staff)") if row[1] != "id"]
                role_weights = {role: {key.lstrip('!'): value for key, value in weights.items() if key != '_ca'} for role, weights in ROLE_WEIGHTS.items()}
                return self.send_json({"metadata": metadata, "app_window": self.app_window_state is not None, "attributes": ATTRIBUTE_NAMES, "personality": PERSONALITY_NAMES, "positions": POSITION_NAMES, "staff_attributes": STAFF_ATTRIBUTE_NAMES, "staff_jobs": jobs, "staff_rating_roles": list(JOB_WEIGHTS), "contract_types": contract_types, "clubs": clubs, "nations": nations, "divisions": divisions, "regions": sorted(REGION_NAMES.values()), "based_nations": based_nations, "squad_statuses": squad_statuses, "roles": ROLE_LABELS, "role_weights": role_weights, "columns": {"players": player_columns, "staff": ["employer", *staff_columns]}, "sortable_columns": {"players": sorted(SORTABLE), "staff": sorted(STAFF_SORTABLE)}})
            if parsed.path == "/api/players":
                return self.players(parse_qs(parsed.query))
            if parsed.path == "/api/staff":
                return self.staff(parse_qs(parsed.query))
            if parsed.path.startswith("/api/player/"):
                player_id = int(parsed.path.rsplit("/", 1)[1])
                with connect(self.database_path) as db:
                    row = db.execute("SELECT * FROM players WHERE id = ?", (player_id,)).fetchone()
                detail = dict(row) if row else {"error": "not found"}
                if row:
                    detail["training_recommendation"] = recommend_training(detail)
                return self.send_json(detail, HTTPStatus.OK if row else HTTPStatus.NOT_FOUND)
            if parsed.path.startswith("/api/staff/"):
                staff_id = int(parsed.path.rsplit("/", 1)[1])
                with connect(self.database_path) as db:
                    row = db.execute("SELECT * FROM staff WHERE id = ?", (staff_id,)).fetchone()
                detail = dict(row) if row else {"error": "not found"}
                if row:
                    role = parse_qs(parsed.query).get("rate_role", [""])[0]
                    if role in JOB_WEIGHTS:
                        detail.update(job_rating(detail, role))
                        detail["rating_role_override"] = True
                    detail["job_rating_weights"] = JOB_WEIGHTS.get(detail.get("job_rating_role"), {})
                return self.send_json(detail, HTTPStatus.OK if row else HTTPStatus.NOT_FOUND)
            if parsed.path == "/api/export.csv":
                return self.export_csv(parse_qs(parsed.query))
            if parsed.path == "/api/team":
                params = parse_qs(parsed.query)
                club = params.get("club", [""])[0]
                with connect(self.database_path) as db:
                    rows = db.execute("SELECT id,name,age,position,current_ability,potential_ability,scout_rating,potential_scout_rating,scout_role,market_value,wage FROM players WHERE club=? ORDER BY current_ability DESC,name", (club,)).fetchall()
                    staff = db.execute(f"SELECT id,name,job,current_ability,potential_ability,wage FROM staff WHERE club=? AND {ACTIVE_STAFF_SQL} ORDER BY job,name", (club,)).fetchall()
                    has_clubs = bool(db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='clubs'").fetchone())
                    club_row = db.execute("SELECT * FROM clubs WHERE name=? COLLATE NOCASE LIMIT 1", (club,)).fetchone() if has_clubs else None
                player_list = [dict(row) for row in rows]
                staff_list = [dict(row) for row in staff]
                cas = [r["current_ability"] for r in player_list if r.get("current_ability") is not None]
                pas = [r["potential_ability"] for r in player_list if r.get("potential_ability") is not None]
                ages = [r["age"] for r in player_list if r.get("age") is not None]
                summary = {
                    "squad_value": sum(r.get("market_value") or 0 for r in player_list),
                    "player_wages": sum(r.get("wage") or 0 for r in player_list),
                    "staff_wages": sum(r.get("wage") or 0 for r in staff_list),
                    "avg_ca": round(sum(cas) / len(cas), 1) if cas else None,
                    "avg_pa": round(sum(pas) / len(pas), 1) if pas else None,
                    "avg_age": round(sum(ages) / len(ages), 1) if ages else None,
                }
                return self.send_json({"club": club, "club_info": dict(club_row) if club_row else None, "summary": summary, "players": player_list, "staff": staff_list})
            name = "index.html" if parsed.path == "/" else parsed.path.lstrip("/")
            if name not in {"index.html", "app.js", "style.css"}:
                return self.send_json({"error": "not found"}, HTTPStatus.NOT_FOUND)
            content_type = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8"}[Path(name).suffix]
            return self.send_bytes((self.static_dir / name).read_bytes(), content_type)
        except (ValueError, sqlite3.Error) as error:
            return self.send_json({"error": str(error)}, HTTPStatus.BAD_REQUEST)

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/heartbeat":
            if self.app_window_state is not None:
                self.app_window_state["connected"] = True
                self.app_window_state["last_seen"] = time.monotonic()
                self.app_window_state["closing_since"] = None
            return self.send_bytes(b"", "text/plain", HTTPStatus.NO_CONTENT)
        if parsed.path == "/api/close":
            if self.app_window_state is not None:
                self.app_window_state["closing_since"] = time.monotonic()
            return self.send_bytes(b"", "text/plain", HTTPStatus.NO_CONTENT)
        if parsed.path != "/api/open-save":
            return self.send_json({"error": "not found"}, HTTPStatus.NOT_FOUND)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 1024 * 1024 * 1024:
                raise ValueError("Save file must be between 1 byte and 1 GiB")
            filename = Path(unquote(self.headers.get("X-Filename", "save.sav"))).name
            if Path(filename).suffix.lower() not in {".sav", ".boss0102", ".gz"}:
                raise ValueError("Select a .sav, .boss0102, or .gz save file")
            safe_stem = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(filename).stem).strip("._") or "save"
            parent = self.cache_directory or self.database_path.resolve().parent
            target = parent / f"cmuniscout_{safe_stem}.sqlite"
            with tempfile.TemporaryDirectory(prefix=".cmuniscout-open-", dir=parent) as temporary:
                source = Path(temporary) / filename
                remaining = length
                with source.open("wb") as stream:
                    while remaining:
                        chunk = self.rfile.read(min(1024 * 1024, remaining))
                        if not chunk:
                            raise ValueError("Upload ended before the declared file size")
                        stream.write(chunk)
                        remaining -= len(chunk)
                from .importers import import_save
                metadata = import_save(source, target)
            type(self).database_path = target.resolve()
            return self.send_json({"ok": True, "database": target.name, "metadata": metadata})
        except (ValueError, OSError, sqlite3.Error, json.JSONDecodeError) as error:
            return self.send_json({"error": str(error)}, HTTPStatus.BAD_REQUEST)

    def players(self, params):
        where, values = build_filter(params)
        order = sort_order(params, SORTABLE, "potential_ability")
        page = max(1, int(params.get("page", ["1"])[0]))
        limit = min(200, max(10, int(params.get("limit", ["50"])[0])))
        with connect(self.database_path) as db:
            total = db.execute(f"SELECT COUNT(*) FROM players{where}", values).fetchone()[0]
            regen_available = bool(db.execute("SELECT 1 FROM players WHERE is_regen IS NOT NULL LIMIT 1").fetchone())
            rows = db.execute(
                f'SELECT * FROM players{where} ORDER BY {order} LIMIT ? OFFSET ?',
                [*values, limit, (page - 1) * limit],
            ).fetchall()
        self.send_json({"total": total, "page": page, "limit": limit, "regen_detection_available": regen_available, "players": [dict(row) for row in rows]})

    def export_csv(self, params):
        where, values = build_filter(params)
        with connect(self.database_path) as db:
            rows = db.execute(f"SELECT * FROM players{where} ORDER BY name COLLATE NOCASE", values)
            output = io.StringIO(newline="")
            writer = csv.writer(output)
            writer.writerow([item[0] for item in rows.description])
            writer.writerows(rows)
        self.send_bytes(output.getvalue().encode("utf-8-sig"), "text/csv; charset=utf-8", extra={"Content-Disposition": "attachment; filename=cmuniscout.csv"})

    def staff(self, params):
        clauses, values = [ACTIVE_STAFF_SQL], []
        for field in ("club", "division", "job", "based_nation", "based_region"):
            value = params.get(field, [""])[0].strip()
            if field == "job" and value == "unemployed":
                continue  # Legacy URL: employment is handled independently below.
            if value: clauses.append(f'"{field}" = ?'); values.append(value)
        nation = params.get("nation", [""])[0].strip()
        if nation:
            clauses.append("(nation = ? OR second_nation = ?)"); values.extend([nation, nation])
        region = params.get("region", [""])[0].strip()
        if region:
            clauses.append("(nation_region = ? OR second_nation_region = ?)"); values.extend([region, region])
        text = params.get("q", [""])[0].strip()
        if text:
            for token in text.split():
                pattern = f"%{token}%"
                clauses.append("(name LIKE ? OR club LIKE ?)")
                values.extend([pattern, pattern])
        if params.get("unemployed", [""])[0] == "1" or params.get("job", [""])[0] == "unemployed":
            clauses.append("is_unemployed = 1")
        numeric = {
            "ca_min": ("current_ability", ">="), "ca_max": ("current_ability", "<="),
            "pa_min": ("potential_ability", ">="), "pa_max": ("potential_ability", "<="),
            "age_min": ("age", ">="), "age_max": ("age", "<="),
            "wage_max": ("wage", "<="),
            "home_rep_min": ("home_reputation", ">="), "home_rep_max": ("home_reputation", "<="),
            "current_rep_min": ("current_reputation", ">="), "current_rep_max": ("current_reputation", "<="),
            "world_rep_min": ("world_reputation", ">="), "world_rep_max": ("world_reputation", "<="),
        }
        for key, (column, operator) in numeric.items():
            raw = params.get(key, [""])[0]
            if raw: clauses.append(f'"{column}" {operator} ?'); values.append(int(raw))
        for attribute in (*STAFF_ATTRIBUTE_NAMES, *PERSONALITY_NAMES):
            for suffix, operator in (("min", ">="), ("max", "<=")):
                raw = params.get(f"attr_{attribute}_{suffix}", [""])[0]
                if raw: clauses.append(f'"{attribute}" {operator} ?'); values.append(int(raw))
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        page = max(1, int(params.get("page", ["1"])[0])); limit = 50
        order = sort_order(params, STAFF_SORTABLE, "current_ability")
        role = params.get("rate_role", [""])[0]
        rating_select = f", {rating_sql(role)} AS selected_job_rating" if role in JOB_WEIGHTS else ""
        employer = "CASE WHEN COALESCE(club, '') <> '' THEN club WHEN COALESCE(national_team, '') <> '' THEN national_team || ' (National team)' WHEN is_unemployed = 1 THEN 'Unemployed' ELSE 'Unknown employer' END AS employer"
        with connect(self.database_path) as db:
            total = db.execute(f"SELECT COUNT(*) FROM staff{where}", values).fetchone()[0]
            rows = db.execute(f"SELECT staff.*, {employer}{rating_select} FROM staff{where} ORDER BY {order} LIMIT ? OFFSET ?", [*values, limit, (page-1)*limit]).fetchall()
        results = [dict(row) for row in rows]
        if role in JOB_WEIGHTS:
            for result in results:
                result["job_rating"] = result.pop("selected_job_rating")
                result["job_rating_role"] = role
        self.send_json({"total": total, "page": page, "limit": limit, "staff": results})


def create_empty_database(database: Path) -> None:
    with connect(database) as db:
        initialise(db)
        insert_metadata(db, {"source_file": None, "source_format": None, "player_count": 0, "staff_count": 0, "save_loaded": False})
        finish(db)


def _static_dir() -> Path:
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        bundled = Path(meipass) / "cmuniscout" / "static"
        if bundled.is_dir():
            return bundled
    return Path(__file__).with_name("static")


def _default_cache_dir() -> Path:
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        try:
            probe = exe_dir / ".cmuniscout-write-test"
            probe.write_bytes(b"")
            probe.unlink()
            return exe_dir
        except OSError:
            fallback = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "CMUniScout"
            fallback.mkdir(parents=True, exist_ok=True)
            return fallback
    return Path.cwd()


def _find_app_browser() -> str | None:
    candidates = [
        shutil.which("msedge"),
        shutil.which("chrome"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
    ]
    for path in candidates:
        if path and Path(path).is_file():
            return path
    return None


def _private_flag(browser: str) -> str:
    return "--inprivate" if Path(browser).stem.lower() == "msedge" else "--incognito"


def _open_private_browser(url: str) -> None:
    browser = _find_app_browser()
    if not browser:
        import webbrowser
        webbrowser.open(url)
        return
    subprocess.Popen(
        [
            browser,
            _private_flag(browser),
            "--disable-extensions",
            "--no-first-run",
            "--no-default-browser-check",
            url,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _wait_until_ready(url: str, timeout: float = 5.0) -> None:
    from urllib.request import urlopen
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urlopen(f"{url}/api/meta", timeout=0.5) as response:
                if response.status == 200:
                    return
        except OSError:
            time.sleep(0.05)


def _launch_app_window(url: str, server: ThreadingHTTPServer) -> tuple[subprocess.Popen | None, Path | None]:
    browser = _find_app_browser()
    if not browser:
        import webbrowser
        webbrowser.open(url)
        return None, None
    profile_dir = Path(tempfile.mkdtemp(prefix="cmuniscout-ui-"))
    started = time.monotonic()
    proc = subprocess.Popen(
        [
            browser,
            "--new-window",
            _private_flag(browser),
            "--disable-extensions",
            f"--app={url}",
            f"--user-data-dir={profile_dir}",
            "--no-first-run",
            "--no-default-browser-check",
            "--window-size=1360,860",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    def _watch() -> None:
        proc.wait()
        if time.monotonic() - started >= 2.0:
            server.shutdown()
    threading.Thread(target=_watch, daemon=True).start()
    return proc, profile_dir


def serve(database: Path | None, host: str, port: int, open_browser: bool = False, app_window: bool = False) -> None:
    extra = {"app_window": True} if app_window else {}
    if database is None:
        cache_dir = _default_cache_dir()
        with tempfile.TemporaryDirectory(prefix=".cmuniscout-empty-", dir=cache_dir) as temporary:
            empty = Path(temporary) / "empty.sqlite"
            create_empty_database(empty)
            _serve(empty, host, port, open_browser, cache_directory=cache_dir, **extra)
    else:
        _serve(database, host, port, open_browser, **extra)


def _start_app_window_watchdog(server: ThreadingHTTPServer, state: dict) -> None:
    """Shut down the server cleanly once the app window closes or stops heartbeating."""
    def _monitor() -> None:
        while not state["stopped"]:
            time.sleep(0.5)
            now = time.monotonic()
            closing = state["closing_since"]
            if closing is not None and now - closing >= 2.5:
                server.shutdown()
                return
            if state["connected"] and now - state["last_seen"] >= 8.0:
                server.shutdown()
                return
            if not state["connected"] and now - state["started"] >= 30.0:
                server.shutdown()
                return
    threading.Thread(target=_monitor, daemon=True).start()


def _serve(database: Path, host: str, port: int, open_browser: bool, cache_directory: Path | None = None, app_window: bool = False) -> None:
    ensure_regen_columns(database)
    refresh_position_labels(database)
    refresh_staff_ratings(database)
    refresh_division_names(database)
    static_dir = _static_dir()
    app_state = {"started": time.monotonic(), "connected": False, "last_seen": 0.0, "closing_since": None, "stopped": False} if app_window else None
    handler = type("ConfiguredScoutHandler", (ScoutHandler,), {"database_path": database.resolve(), "static_dir": static_dir, "cache_directory": cache_directory, "app_window_state": app_state})
    try:
        server = ThreadingHTTPServer((host, port), handler)
    except OSError:
        if app_window and port != 0:
            server = ThreadingHTTPServer((host, 0), handler)
        else:
            raise
    server.daemon_threads = True
    url = f"http://{host}:{server.server_port}"
    if sys.stdout is not None:
        print(f"CMUniScout: {url}", flush=True)
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    _wait_until_ready(url)
    profile_dir: Path | None = None
    if app_window:
        _, profile_dir = _launch_app_window(url, server)
        _start_app_window_watchdog(server, app_state)
    elif open_browser:
        _open_private_browser(url)
    try:
        while server_thread.is_alive():
            server_thread.join(timeout=0.5)
    except KeyboardInterrupt:
        server.shutdown()
    finally:
        if app_state is not None:
            app_state["stopped"] = True
        server.server_close()
        if profile_dir is not None:
            shutil.rmtree(profile_dir, ignore_errors=True)
