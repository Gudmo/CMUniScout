from __future__ import annotations

import base64
import gzip
import json
import os
import sqlite3
import struct
from pathlib import Path
from typing import Any

from .database import finish, initialise, insert_clubs, insert_metadata, insert_players, insert_staff
from .model import ATTRIBUTE_NAMES, PERSONALITY_NAMES, POSITION_NAMES, STAFF_ATTRIBUTE_NAMES, STAFF_JOB_NAMES, short_position
from .nations import nation_name
from .ratings import calculate_ratings
from .search_data import NATION_REGIONS, REGION_NAMES, EU_ELIGIBLE, cm_date, contract_fields
from datetime import date, timedelta
from .staff_employment import employment_fields
from .competitions import COMPETITION_NAMES


def division_name(value, names=None):
    if value is None or value == "":
        return ""
    try:
        identifier = int(value)
    except (ValueError, TypeError):
        return str(value)
    if identifier < 0:
        return ""
    return (names if names is not None else COMPETITION_NAMES).get(identifier, f"Unknown division ({identifier})")


def boss_division_names(blocks):
    names = dict(COMPETITION_NAMES)
    for key in ('g:["leagues"]', 'g:["hiddenLeagues"]'):
        block = blocks.get(key)
        if not isinstance(block, list) or len(block) < 2:
            continue
        payload = json.loads(block[1]).get(key, {})
        entries = payload.get("$m", []) if isinstance(payload, dict) else []
        for identifier, league in entries:
            if isinstance(league, dict):
                name = league.get("name") or league.get("short")
                if isinstance(name, str) and name.strip():
                    names[int(league.get("id", identifier))] = name.strip()
    return names


STAFF_INTRINSIC_FIELDS = {
    "coaching_gks": "coaching_goalkeepers",
    "coaching": "coaching",
    "judgement": "judgement",
    "judging_potential": "judging_potential",
    "man_handling": "man_handling",
    "motivating": "motivating",
    "physiotherapy": "physiotherapy",
    "tactics": "tactics",
}


def _staff_attribute_value(current_ability: int | None, intrinsic: int) -> int:
    """Convert a signed CM staff intrinsic using the game's banker's rounding."""
    value = round(((current_ability or 0) + 100 + 2 * intrinsic) / 16)
    return max(1, min(20, value))


def _apply_staff_intrinsics(attrs: dict[str, int], current_ability: int | None, intrinsic: dict | None) -> None:
    for source, target in STAFF_INTRINSIC_FIELDS.items():
        value = (intrinsic or {}).get(source)
        if isinstance(value, int):
            attrs[target] = _staff_attribute_value(current_ability, value)


def _entity_records(blocks: dict[str, Any], family: str):
    prefix = f'e:["{family}"]:'
    for name, block in blocks.items():
        if name.startswith(prefix) and isinstance(block, list) and len(block) >= 2:
            payload = json.loads(block[1])
            if isinstance(payload, dict):
                yield from (value for value in payload.values() if isinstance(value, dict))


def _decode_blob(value: Any, expected: int) -> list[int]:
    if not isinstance(value, dict) or not isinstance(value.get("$b"), str):
        return [0] * expected
    decoded = base64.b64decode(value["$b"], validate=True)
    if len(decoded) != expected:
        raise ValueError(f"Expected {expected} decoded bytes, found {len(decoded)}")
    return list(decoded)


BOSS_JOB_ALIASES = {"unnamed_14": "player_staff"}

# Anchor clubs with canonical 3.9.68 nation IDs in 44..183 (where 3.9.60
# shifted IDs down by 1 because Taiwan was at 183 instead of Chinese Taipei at 43).
_BOSS_NATION_ANCHORS = {
    "Arsenal": 61,
    "Liverpool": 61,
    "Manchester United": 61,
    "Chelsea": 61,
    "Brentford": 61,
    "AC Milan": 95,
    "Juventus": 95,
    "Ajax": 84,
    "Real Madrid": 172,
    "Barcelona": 172,
    "Celtic": 161,
}


def _boss_nation_mapper(clubs: list[dict]):
    """Detect whether a Boss save uses 3.9.60 (Taiwan=183) or 3.9.68 (Chinese Taipei=43) nation IDs."""
    matches_3968 = 0
    matches_3960 = 0
    for club in clubs:
        expected = _BOSS_NATION_ANCHORS.get(club.get("name"))
        nation = club.get("nation")
        if expected is not None and isinstance(nation, int):
            if nation == expected:
                matches_3968 += 1
            elif nation == expected - 1:
                matches_3960 += 1
    if matches_3960 > matches_3968:
        def remap(value):
            if not isinstance(value, int):
                return value
            if value == 183:
                return 43
            if 43 <= value <= 182:
                return value + 1
            return value
        return remap
    return lambda value: value


def _normalise_boss_job(value):
    return BOSS_JOB_ALIASES.get(value, value)


CLUB_STATUS_NAMES = {1: "Professional", 2: "Semi-Professional", 3: "Amateur"}


def _person_name(person: dict | None) -> str:
    if not isinstance(person, dict):
        return ""
    common = str(person.get("common") or "").strip()
    if common:
        return common
    return " ".join(part for part in (str(person.get("first") or "").strip(), str(person.get("second") or "").strip()) if part)


def load_boss(path: Path) -> tuple[dict, list[dict], list[dict]]:
    metadata, rows, staff_rows, _ = load_boss_full(path)
    return metadata, rows, staff_rows


def load_boss_full(path: Path) -> tuple[dict, list[dict], list[dict], list[dict]]:
    with gzip.open(path, "rt", encoding="utf-8-sig") as stream:
        bundle = json.load(stream)
    if bundle.get("format") != "boss0102-save-bundle":
        raise ValueError("Not a Boss 01/02 save bundle")
    blocks = bundle["blocks"]
    division_names = boss_division_names(blocks)
    clubs = list(_entity_records(blocks, "clubs"))
    map_nation = _boss_nation_mapper(clubs)
    people = list(_entity_records(blocks, "people"))
    people_by_id = {person.get("id"): person for person in people}
    club_names = {item["id"]: item.get("name", "") for item in clubs}
    club_reputations = {item["id"]: item.get("reputation") for item in clubs}
    club_divisions = {item["id"]: item.get("division") for item in clubs}
    club_nations = {item["id"]: map_nation(item.get("nation")) for item in clubs}
    national_teams = {item["id"]: nation_name(map_nation(item.get("nation"))) for item in _entity_records(blocks, "ntSides")}
    game_year = 1970
    game_day = 0
    if isinstance(bundle.get("gameDate"), int):
        from datetime import datetime, timezone
        game_datetime = datetime.fromtimestamp(bundle["gameDate"] / 1000, tz=timezone.utc)
        game_year = game_datetime.year
        game_day = game_datetime.timetuple().tm_yday - 1

    today = cm_date(game_year, game_day)
    arranged_transfers = set()
    for key, block in blocks.items():
        if key.startswith('e:["market","deals"]:'):
            for deal in json.loads(block[1]).values():
                # Scheduled, agreed transfers (19); completed moves (20),
                # bids and negotiations are not future transfers.
                if isinstance(deal, dict) and deal.get("status") == 19 and isinstance(deal.get("date"), int) and not deal.get("loan"):
                    arranged_transfers.add(deal.get("player"))
    rows = []
    for person in people:
        player = person.get("player")
        if not isinstance(player, dict):
            continue
        attrs = dict(zip(ATTRIBUTE_NAMES, _decode_blob(player.get("attributes"), 42)))
        positions = dict(zip(POSITION_NAMES, _decode_blob(player.get("positions"), 12)))
        personality = dict(zip(PERSONALITY_NAMES, person.get("personality") or []))
        common = str(person.get("common") or "").strip()
        first = str(person.get("first") or "").strip()
        second = str(person.get("second") or "").strip()
        born = person.get("born") if isinstance(person.get("born"), list) else None
        birth_year = born[0] if born else person.get("birth_year")
        contract = person.get("contract") if isinstance(person.get("contract"), dict) else {}
        end = date(1970, 1, 1) + timedelta(days=contract["end"]) if isinstance(contract.get("end"), int) and contract["end"] > 0 else None
        if contract and end is None and isinstance(person.get("contract_end"), list) and len(person["contract_end"]) >= 2:
            end = cm_date(*person["contract_end"][:2])
        based_id = club_nations.get(person.get("club"))
        nation_id = map_nation(person.get("nation"))
        second_nation_id = map_nation(person.get("second_nation"))
        raw_squad = player.get("squad_number")
        row = {
            "source_id": person.get("id"),
            "name": common or " ".join(part for part in (first, second) if part),
            "first_name": first,
            "second_name": second,
            "common_name": common,
            "club_id": person.get("club"),
            "club": club_names.get(person.get("club"), ""),
            "nation_id": nation_id,
            "nation": nation_name(nation_id),
            "birth_year": birth_year,
            "age": game_year - birth_year - (1 if born and game_day < born[1] else 0) if isinstance(birth_year, int) else None,
            "job": _normalise_boss_job(person.get("job")),
            "position": short_position(positions),
            "current_ability": player.get("ca"),
            "potential_ability": player.get("pa"),
            "wage": contract.get("wage", person.get("wage")),
            "market_value": person.get("value"),
            "squad_number": abs(raw_squad) if isinstance(raw_squad, int) and raw_squad != 0 else None,
            "morale": player.get("morale"),
            "home_reputation": (player.get("reputation") or [None, None, None])[0],
            "current_reputation": (player.get("reputation") or [None, None, None])[1],
            "world_reputation": (player.get("reputation") or [None, None, None])[2],
            "club_reputation": club_reputations.get(person.get("club")),
            "international_caps": person.get("caps"),
            "international_goals": person.get("intl_goals"),
            "joined_year": person.get("joined", [None])[0] if person.get("joined") else None,
            "contract_end_year": person.get("contract_end", [None])[0] if person.get("contract_end") else None,
            "division_id": club_divisions.get(person.get("club")),
            "division": division_name(club_divisions.get(person.get("club")), division_names),
            "sale_value": None,
            "contract_type": {1: "Monthly", 2: "Full Time"}.get(contract.get("type"), "None" if not contract else str(contract.get("type"))),
            "is_free_agent": 1 if person.get("club") is None else 0,
            "is_regen": int(person.get("regen") is True),
            "second_nation": nation_name(second_nation_id),
            "nation_region": NATION_REGIONS.get(nation_id, ""),
            "second_nation_region": NATION_REGIONS.get(second_nation_id, ""),
            "based_nation": nation_name(based_id) if based_id is not None else "",
            "based_region": NATION_REGIONS.get(based_id, ""),
            "is_eu": int(nation_id in EU_ELIGIBLE or second_nation_id in EU_ELIGIBLE),
            "regen_source_id": person.get("from") if person.get("regen") is True else None,
            "regen_source_name": None,
        }
        row.update(contract_fields(end, today, contract.get("flags") if contract else 0, contract.get("status"), contract.get("clauses"), contract.get("clauseFee"), arranged=person.get("id") in arranged_transfers or bool(contract.get("leaving")), bosman=bool(contract.get("leaving")), has_contract=bool(contract)))
        if end:
            row["contract_end_year"] = end.year
        donor = people_by_id.get(row["regen_source_id"])
        if donor:
            row["regen_source_name"] = donor.get("common") or " ".join(
                str(donor.get(key) or "").strip() for key in ("first", "second")
            ).strip()
        row.update(attrs)
        row.update(personality)
        row.update({f"pos_{key}": value for key, value in positions.items()})
        row.update(calculate_ratings(row, positions))
        row.update(_potential_scout_ratings(row, attrs, player.get("intrinsic"), positions, boss=True))
        rows.append(row)
    staff_rows = []
    for person in people:
        staff = person.get("staff")
        if not isinstance(staff, dict):
            continue
        attrs = dict(zip(STAFF_ATTRIBUTE_NAMES, _decode_blob(staff.get("attributes"), 21)))
        _apply_staff_intrinsics(attrs, staff.get("ca"), staff.get("intrinsic"))
        personality = dict(zip(PERSONALITY_NAMES, person.get("personality") or []))
        common = str(person.get("common") or "").strip()
        first = str(person.get("first") or "").strip()
        second = str(person.get("second") or "").strip()
        born = person.get("born") if isinstance(person.get("born"), list) else None
        birth_year = born[0] if born else person.get("birth_year")
        club_id = person.get("club")
        nation_id = map_nation(person.get("nation"))
        second_nation_id = map_nation(person.get("second_nation"))
        based_id = club_nations.get(club_id)
        reputation = staff.get("reputation") or [None, None, None]
        row = {
            "source_id": person.get("id"), "name": common or " ".join(x for x in (first, second) if x),
            "club_id": club_id, "club": club_names.get(club_id, ""),
            "division": division_name(club_divisions.get(club_id), division_names),
            "division_id": club_divisions.get(club_id),
            "nation_id": nation_id, "nation": nation_name(nation_id),
            "second_nation": nation_name(second_nation_id),
            "nation_region": NATION_REGIONS.get(nation_id, ""),
            "second_nation_region": NATION_REGIONS.get(second_nation_id, ""),
            "based_nation": nation_name(based_id) if based_id is not None else "",
            "based_region": NATION_REGIONS.get(based_id, ""),
            "age": game_year - birth_year - (1 if born and game_day < born[1] else 0) if isinstance(birth_year, int) else None,
            "job": _normalise_boss_job(person.get("job")), "current_ability": staff.get("ca"),
            "is_retired": int(person.get("retired") is not None and person.get("retired") is not False),
            "potential_ability": staff.get("pa"), "wage": person.get("wage"),
            "home_reputation": reputation[0], "current_reputation": reputation[1], "world_reputation": reputation[2],
        }
        row.update(employment_fields(club_id, _normalise_boss_job(person.get("national_job")), national_teams.get(person.get("national_team"), "")))
        row.update(personality); row.update(attrs); staff_rows.append(row)
    stadiums_by_id = {item["id"]: item for item in _entity_records(blocks, "stadiums") if "id" in item}
    finance_by_club = {item["club"]: item for item in _entity_records(blocks, "finance") if "club" in item}
    board_by_club = {item["club"]: item for item in _entity_records(blocks, "board") if "club" in item}
    club_rows = []
    for club in clubs:
        cid = club.get("id")
        name = str(club.get("name") or "").strip()
        if not name:
            continue
        nation_id = map_nation(club.get("nation"))
        stadium = stadiums_by_id.get(club.get("stadium")) or {}
        reserve_stadium = stadiums_by_id.get(club.get("reserve_stadium")) or {}
        fin = finance_by_club.get(cid) or {}
        brd = board_by_club.get(cid) or {}
        att = club.get("attendance") if isinstance(club.get("attendance"), list) else []
        own_ground = club.get("ownGround") if club.get("ownGround") is not None else club.get("own_stadium")
        allowance = brd.get("allowance")
        spend = brd.get("spend")
        transfer_budget = round(allowance - (spend or 0)) if isinstance(allowance, (int, float)) else None
        rivals = [club_names[rid] for rid in (club.get("rivals") or []) if rid in club_names and club_names[rid]]
        fav_staff = [_person_name(people_by_id.get(pid)) for pid in (club.get("favourite_staff") or [])]
        dis_staff = [_person_name(people_by_id.get(pid)) for pid in (club.get("disliked_staff") or [])]
        club_rows.append({
            "source_id": cid,
            "name": name,
            "short_name": str(club.get("short") or "").strip(),
            "nation_id": nation_id,
            "nation": nation_name(nation_id),
            "division_id": club.get("division"),
            "division": division_name(club.get("division"), division_names),
            "last_division": division_name(club.get("last_division"), division_names),
            "last_position": club.get("last_position") if isinstance(club.get("last_position"), int) and club.get("last_position") > 0 else None,
            "reputation": club.get("reputation"),
            "status": CLUB_STATUS_NAMES.get(club.get("status"), str(club.get("status") or "")),
            "training": club.get("training"),
            "plc": int(bool(club.get("plc"))),
            "stadium_name": str(stadium.get("name") or "").strip(),
            "stadium_capacity": stadium.get("capacity"),
            "stadium_seating": stadium.get("seating"),
            "stadium_expansion": stadium.get("expansion"),
            "stadium_covered": int(bool(stadium.get("covered"))) if "covered" in stadium else None,
            "stadium_undersoil_heating": int(bool(stadium.get("undersoil_heating"))) if "undersoil_heating" in stadium else None,
            "own_stadium": int(bool(own_ground)) if own_ground is not None else None,
            "reserve_stadium": str(reserve_stadium.get("name") or "").strip(),
            "avg_attendance": att[0] if len(att) > 0 else None,
            "min_attendance": att[1] if len(att) > 1 else None,
            "max_attendance": att[2] if len(att) > 2 else None,
            "cash": club.get("cash"),
            "balance": round(fin["balance"]) if isinstance(fin.get("balance"), (int, float)) else club.get("cash"),
            "season_start_balance": round(fin["start"]) if isinstance(fin.get("start"), (int, float)) else None,
            "transfer_budget": transfer_budget,
            "transfer_spend": round(spend) if isinstance(spend, (int, float)) else None,
            "wage_bill": round(fin["wageBill"]) if isinstance(fin.get("wageBill"), (int, float)) else None,
            "top_wage": round(fin["topWage"]) if isinstance(fin.get("topWage"), (int, float)) else None,
            "wage_ceiling": round(fin["wageCeiling"]) if isinstance(fin.get("wageCeiling"), (int, float)) else None,
            "instalments": round(fin["instalments"]) if isinstance(fin.get("instalments"), (int, float)) else None,
            "tickets_sold": fin.get("ticketsSold"),
            "board_confidence": brd.get("confidence"),
            "supporters_confidence": brd.get("supporters"),
            "players_confidence": brd.get("players"),
            "staff_confidence": brd.get("staff"),
            "chairman": _person_name(people_by_id.get(club.get("chairman"))),
            "manager": _person_name(people_by_id.get(club.get("manager"))),
            "assistant_manager": _person_name(people_by_id.get(club.get("assistant"))),
            "rivals": ", ".join(rivals),
            "favourite_staff": ", ".join(x for x in fav_staff if x),
            "disliked_staff": ", ".join(x for x in dis_staff if x),
        })
    metadata = {
        "source_format": "boss0102",
        "source_file": path.name,
        "game_version": bundle.get("version"),
        "save_format": bundle.get("saveFormat"),
        "title": bundle.get("title"),
        "game_date_unix_ms": bundle.get("gameDate"),
        "player_count": len(rows),
        "staff_count": len(staff_rows),
        "staff_retirement_flags": True,
    }
    return metadata, rows, staff_rows, club_rows


def _read_si_blocks(path: Path) -> tuple[int, int, dict[str, bytes]]:
    with path.open("rb") as stream:
        raw = stream.read(12)
        if len(raw) != 12:
            raise ValueError("Truncated CM save header")
        container_type, version, count = struct.unpack("<III", raw)
        if container_type not in (3, 4) or count > 1000:
            raise ValueError("Not a supported CM 01/02 save")
        entries = []
        for _ in range(count):
            position, size, raw_name = struct.unpack("<II260s", stream.read(268))
            name = raw_name.split(b"\0", 1)[0].decode("latin-1")
            entries.append((name, position, size))
        blocks: dict[str, bytes] = {}
        for name, position, size in entries:
            stream.seek(position)
            if container_type == 3:
                data = stream.read(size)
                if len(data) != size:
                    raise ValueError(f"Truncated block {name}")
            else:
                output = bytearray()
                while len(output) < size:
                    marker_raw = stream.read(1)
                    if not marker_raw:
                        raise ValueError(f"Truncated RLE block {name}")
                    marker = marker_raw[0]
                    if marker <= 128:
                        output.append(marker)
                    else:
                        value = stream.read(1)
                        if not value:
                            raise ValueError(f"Truncated RLE run in {name}")
                        output.extend(value * (marker - 128))
                if len(output) != size:
                    raise ValueError(f"Decoded size mismatch in {name}")
                data = bytes(output)
            blocks[name] = data
    return container_type, version, blocks


def _records(data: bytes, size: int):
    if len(data) % size:
        raise ValueError(f"Block size {len(data)} is not divisible by record size {size}")
    return (memoryview(data)[offset:offset + size] for offset in range(0, len(data), size))


def _text(record, offset: int, size: int) -> str:
    return bytes(record[offset:offset + size]).split(b"\0", 1)[0].decode("latin-1", errors="replace").strip()


def _i32(record, offset: int) -> int:
    return struct.unpack_from("<i", record, offset)[0]


def _u16(record, offset: int) -> int:
    return struct.unpack_from("<H", record, offset)[0]


def _relative_high(value: int, ability: int) -> int:
    temp = value / 10 + ability / 20 + 10
    return max(1, min(20, int((temp * temp / 30) + (temp / 3) + 0.5)))


def _relative_low(value: int, ability: int) -> int:
    temp = value / 10 + ability / 200 + 10
    return max(1, min(20, int((temp * temp / 30) + (temp / 3) + 0.5)))


def _convert_cm_attributes(attrs: dict[str, int], positions: dict[str, int], ca: int) -> None:
    for name in ("anticipation", "decisions", "heading", "long_shots", "passing", "penalties", "positioning", "tackling"):
        attrs[name] = _relative_high(attrs[name], ca)
    goalkeeper = positions["goalkeeper"] >= 15
    gk_names = ("handling", "reflexes", "one_on_ones")
    outfield_names = ("crossing", "dribbling", "finishing", "marking", "off_the_ball", "throw_ins", "vision")
    for name in gk_names:
        attrs[name] = (_relative_high if goalkeeper else _relative_low)(attrs[name], ca)
    for name in outfield_names:
        attrs[name] = (_relative_low if goalkeeper else _relative_high)(attrs[name], ca)


def _project_player_attributes(current: dict[str, int], intrinsic: dict | None, positions: dict[str, int], ability: int) -> dict[str, int]:
    projected = dict(current)
    raw = dict(intrinsic or {})
    if "creativity" in raw:
        raw["vision"] = raw.pop("creativity")
    goalkeeper = positions.get("goalkeeper", 0) >= 15
    high = {"anticipation", "decisions", "heading", "long_shots", "passing", "penalties", "positioning", "tackling"}
    gk_names = {"handling", "reflexes", "one_on_ones"}
    outfield = {"crossing", "dribbling", "finishing", "marking", "off_the_ball", "throw_ins", "vision"}
    for name, value in raw.items():
        if name in high:
            projected[name] = _relative_high(value, ability)
        elif name in gk_names:
            projected[name] = (_relative_high if goalkeeper else _relative_low)(value, ability)
        elif name in outfield:
            projected[name] = (_relative_low if goalkeeper else _relative_high)(value, ability)
    return projected


def _project_boss_player_attributes(current: dict[str, int], intrinsic: dict | None, current_ability: int, ability: int) -> dict[str, int]:
    """Apply the CA-driven change to Boss's saved display values.

    Boss's named intrinsic values predict attribute *changes* through the
    relative curve, but its saved 1–20 display values have a different base.
    Anchoring at the saved value also makes a zero CA gap an identity.
    """
    projected = dict(current)
    for source, value in (intrinsic or {}).items():
        name = "vision" if source == "creativity" else source
        if name in current and isinstance(value, int):
            change = _relative_high(value, ability) - _relative_high(value, current_ability)
            projected[name] = max(1, min(20, current[name] + change))
    return projected


def _potential_scout_ratings(row: dict, attrs: dict[str, int], intrinsic: dict | None, positions: dict[str, int], *, boss: bool = False) -> dict[str, float]:
    ability = row.get("potential_ability") or row.get("current_ability") or 0
    projected = dict(row)
    if boss:
        projected.update(_project_boss_player_attributes(attrs, intrinsic, row.get("current_ability") or 0, ability))
    else:
        projected.update(_project_player_attributes(attrs, intrinsic, positions, ability))
    projected["current_ability"] = ability
    ratings = calculate_ratings(projected, positions)
    return {
        "potential_scout_rating": ratings["scout_rating"],
        **{f"potential_scout_{role}": ratings[f"scout_{role}"] for role in ("gk", "d", "dm", "m", "am", "w", "a")},
    }


def _contract_type_label(code: int | None) -> str:
    if code is None:
        return "None"
    part_time = bool(code & 0x80)
    base = code & 0x3F
    if base == 1: kind = "Monthly"
    elif base == 5: kind = "Trial"
    elif base in (6, 7): kind = "Loan"
    elif base in (3, 4): kind = "N/A"
    else: kind = "Contract"
    return ("Part Time " if part_time else "Full Time ") + kind


def load_cm0102(path: Path) -> tuple[dict, list[dict], list[dict]]:
    metadata, rows, staff_rows, _ = load_cm0102_full(path)
    return metadata, rows, staff_rows


def load_cm0102_full(path: Path) -> tuple[dict, list[dict], list[dict], list[dict]]:
    container_type, version, blocks = _read_si_blocks(path)
    required = {"first_names.dat", "second_names.dat", "common_names.dat", "nation.dat", "club.dat", "club_comp.dat", "player.dat", "staff.dat", "contract.dat", "general.dat"}
    missing = required - blocks.keys()
    if missing:
        raise ValueError(f"CM save is missing required blocks: {', '.join(sorted(missing))}")

    first_names = [_text(item, 0, 51) for item in _records(blocks["first_names.dat"], 60)]
    second_names = [_text(item, 0, 51) for item in _records(blocks["second_names.dat"], 60)]
    common_names = [_text(item, 0, 51) for item in _records(blocks["common_names.dat"], 60)]
    nations = [(_i32(item, 0), _text(item, 4, 51)) for item in _records(blocks["nation.dat"], 290)]
    nation_records = list(_records(blocks["nation.dat"], 290))
    nation_regions = {i: REGION_NAMES.get(item[118], "") for i, item in enumerate(nation_records)}
    eu_nations = {i for i, item in enumerate(nation_records) if item[127] == 2}
    divisions = [(_i32(item, 0), _text(item, 4, 51)) for item in _records(blocks["club_comp.dat"], 107)]
    stadiums = []
    if "stadium.dat" in blocks and len(blocks["stadium.dat"]) % 74 == 0:
        for item in _records(blocks["stadium.dat"], 74):
            stadiums.append({
                "id": _i32(item, 0),
                "name": _text(item, 4, 51),
                "capacity": _i32(item, 60),
                "seating": _i32(item, 64),
                "expansion": _i32(item, 68),
                "covered": int(bool(item[72])),
                "undersoil_heating": int(bool(item[73])),
            })
    clubs = []
    club_rows = []
    for item in _records(blocks["club.dat"], 581):
        division_index = _i32(item, 87)
        division = divisions[division_index] if 0 <= division_index < len(divisions) else (None, "")
        last_div_index = _i32(item, 91)
        last_div = divisions[last_div_index] if 0 <= last_div_index < len(divisions) else (None, "")
        nation_index = _i32(item, 83)
        nation_entry = nations[nation_index] if 0 <= nation_index < len(nations) else (None, "")
        stadium_index = _i32(item, 105)
        stadium = stadiums[stadium_index] if 0 <= stadium_index < len(stadiums) else {}
        res_stadium_index = _i32(item, 110)
        res_stadium = stadiums[res_stadium_index] if 0 <= res_stadium_index < len(stadiums) else {}
        club_name = _text(item, 4, 51)
        clubs.append((_i32(item, 0), club_name, _u16(item, 128), division[0], division[1], nation_index))
        if club_name:
            cash = _i32(item, 101)
            club_rows.append({
                "source_id": _i32(item, 0),
                "name": club_name,
                "short_name": _text(item, 56, 26),
                "nation_id": nation_entry[0],
                "nation": nation_entry[1],
                "division_id": division[0],
                "division": division[1],
                "last_division": last_div[1],
                "last_position": item[95] or None,
                "reputation": _u16(item, 128),
                "status": CLUB_STATUS_NAMES.get(item[100], ""),
                "training": item[127] or None,
                "plc": int(bool(item[130])),
                "stadium_name": stadium.get("name", ""),
                "stadium_capacity": stadium.get("capacity"),
                "stadium_seating": stadium.get("seating"),
                "stadium_expansion": stadium.get("expansion"),
                "stadium_covered": stadium.get("covered"),
                "stadium_undersoil_heating": stadium.get("undersoil_heating"),
                "own_stadium": int(bool(item[109])),
                "reserve_stadium": res_stadium.get("name", ""),
                "avg_attendance": _i32(item, 115),
                "min_attendance": _i32(item, 119),
                "max_attendance": _i32(item, 123),
                "cash": cash,
                "balance": cash,
            })

    game_day, game_year, _ = struct.unpack_from("<HHi", blocks["general.dat"], 3944)
    raw_players = []
    for item in _records(blocks["player.dat"], 70):
        ca = _u16(item, 5)
        positions = dict(zip(POSITION_NAMES, struct.unpack_from("12b", item, 15)))
        intrinsic_attrs = dict(zip(ATTRIBUTE_NAMES, struct.unpack_from("42b", item, 27)))
        attrs = dict(intrinsic_attrs)
        _convert_cm_attributes(attrs, positions, ca)
        raw_players.append({
            "id": _i32(item, 0), "ca": ca, "pa": _u16(item, 7),
            "positions": positions, "attributes": attrs, "intrinsic": intrinsic_attrs,
        })
    raw_staff = []
    for item in _records(blocks["nonplayer.dat"], 68):
        ca = _u16(item, 4)
        raw_attrs = list(item[14:35])
        attrs = dict(zip(STAFF_ATTRIBUTE_NAMES, raw_attrs))
        for source, target in STAFF_INTRINSIC_FIELDS.items():
            index = STAFF_ATTRIBUTE_NAMES.index(target)
            signed = raw_attrs[index] if raw_attrs[index] < 128 else raw_attrs[index] - 256
            attrs[target] = _staff_attribute_value(ca, signed)
        raw_staff.append({
            "ca": ca, "pa": _u16(item, 6),
            "reputation": (_u16(item, 8), _u16(item, 10), _u16(item, 12)),
            "attributes": attrs,
        })
    contract_data = blocks["contract.dat"]
    pre_count, contract_count = struct.unpack_from("<ii", contract_data, 0)
    contract_start = 8 + pre_count * 21
    if pre_count > 0:
        contract_count = _i32(contract_data, contract_start - 4)
    contracts: dict[int, list[dict]] = {}
    for offset in range(contract_start, min(len(contract_data), contract_start + contract_count * 80), 80):
        record = memoryview(contract_data)[offset:offset + 80]
        staff_index = _i32(record, 0)
        contracts.setdefault(staff_index, []).append({"club_index": _i32(record, 4), "wage": _i32(record, 12), "type": record[53], "end": cm_date(_u16(record, 47), _u16(record, 45)), "flags": record[78], "squad": record[79] >> 4, "clauses": list(record[28:33]), "fee": _i32(record, 33), "bosman": bool(record[73]), "arranged": _i32(record, 74) >= 0})

    def lookup(values, index, default=None):
        return values[index] if 0 <= index < len(values) else default

    rows = []
    for staff_record_index, item in enumerate(_records(blocks["staff.dat"], 110)):
        player_index = _i32(item, 97)
        player = lookup(raw_players, player_index)
        if player is None:
            continue
        first = lookup(first_names, _i32(item, 4), "")
        second = lookup(second_names, _i32(item, 8), "")
        common = lookup(common_names, _i32(item, 12), "")
        nation_index = _i32(item, 26)
        second_nation_index = _i32(item, 30)
        club_index = _i32(item, 57)
        nation = lookup(nations, nation_index, (None, ""))
        club = lookup(clubs, club_index, (None, "", None, None, "", None))
        player_contracts = contracts.get(staff_record_index, [])
        contract = next((value for value in player_contracts if value["club_index"] == club_index), player_contracts[0] if player_contracts else None)
        born_day, born_year, _ = struct.unpack_from("<HHi", item, 16)
        if not born_year:
            born_year = game_year - _u16(item, 24)
        row = {
            "source_id": _i32(item, 0),
            "name": common or " ".join(value for value in (first, second) if value),
            "first_name": first, "second_name": second, "common_name": common,
            "club_id": club[0], "club": club[1],
            "nation_id": nation[0], "nation": nation[1],
            "birth_year": born_year,
            "age": game_year - born_year - (1 if game_day < born_day else 0),
            "job": "player",
            "position": short_position(player["positions"]),
            "current_ability": player["ca"], "potential_ability": player["pa"],
            "wage": contract["wage"] if contract else _i32(item, 78), "market_value": _i32(item, 82),
            "squad_number": blocks["player.dat"][player_index * 70 + 4] or None,
            "morale": blocks["player.dat"][player_index * 70 + 69],
            "home_reputation": _u16(blocks["player.dat"], player_index * 70 + 9),
            "current_reputation": _u16(blocks["player.dat"], player_index * 70 + 11),
            "world_reputation": _u16(blocks["player.dat"], player_index * 70 + 13),
            "club_reputation": club[2],
            "international_caps": item[34], "international_goals": item[35],
            "joined_year": _u16(item, 64), "contract_end_year": _u16(item, 72),
            "division_id": club[3], "division": club[4], "sale_value": None,
            "contract_type": _contract_type_label(contract["type"] if contract else None),
            "is_free_agent": 1 if club_index < 0 else 0,
            "second_nation": lookup(nations, second_nation_index, (None, ""))[1],
            "nation_region": nation_regions.get(nation_index, ""),
            "second_nation_region": nation_regions.get(second_nation_index, ""),
            "based_nation": lookup(nations, club[5], (None, ""))[1] if club[5] is not None else "",
            "based_region": nation_regions.get(club[5], ""),
            "is_eu": int(nation_index in eu_nations or second_nation_index in eu_nations),
        }
        c = contract or {}
        row.update(contract_fields(c.get("end"), cm_date(game_year, game_day), c.get("flags", 0), c.get("squad"), c.get("clauses"), c.get("fee"), arranged=c.get("arranged"), bosman=c.get("bosman"), has_contract=bool(contract)))
        if c.get("end"):
            row["contract_end_year"] = c["end"].year
        row.update(player["attributes"])
        row.update(dict(zip(PERSONALITY_NAMES, item[86:94])))
        row.update({f"pos_{key}": value for key, value in player["positions"].items()})
        row.update(calculate_ratings(row, player["positions"]))
        row.update(_potential_scout_ratings(row, player["attributes"], player["intrinsic"], player["positions"]))
        rows.append(row)
    staff_rows = []
    national_team_names = {
        _i32(record, 0): lookup(nations, _i32(record, 83), (None, ""))[1]
        for record in _records(blocks.get("nat_club.dat", b""), 581)
    }
    for item in _records(blocks["staff.dat"], 110):
        data = lookup(raw_staff, _i32(item, 105))
        if data is None:
            continue
        first = lookup(first_names, _i32(item, 4), ""); second = lookup(second_names, _i32(item, 8), ""); common = lookup(common_names, _i32(item, 12), "")
        nation_index = _i32(item, 26); second_nation_index = _i32(item, 30)
        nation = lookup(nations, nation_index, (None, "")); club = lookup(clubs, _i32(item, 57), (None, "", None, None, "", None))
        born_day, born_year, _ = struct.unpack_from("<HHi", item, 16)
        if not born_year: born_year = game_year - _u16(item, 24)
        row = {
            "source_id": _i32(item, 0), "name": common or " ".join(x for x in (first, second) if x),
            "club_id": club[0], "club": club[1], "division": club[4], "division_id": club[3],
            "nation_id": nation[0], "nation": nation[1],
            "second_nation": lookup(nations, second_nation_index, (None, ""))[1],
            "nation_region": nation_regions.get(nation_index, ""),
            "second_nation_region": nation_regions.get(second_nation_index, ""),
            "based_nation": lookup(nations, club[5], (None, ""))[1] if club[5] is not None else "",
            "based_region": nation_regions.get(club[5], ""),
            "age": game_year - born_year - (1 if game_day < born_day else 0),
            "job": STAFF_JOB_NAMES.get(item[61], f"job_{item[61]}"), "current_ability": data["ca"], "potential_ability": data["pa"], "wage": _i32(item, 78),
            "home_reputation": data["reputation"][0], "current_reputation": data["reputation"][1], "world_reputation": data["reputation"][2],
        }
        national_reference = _i32(item, 36)
        national_name = national_team_names.get(national_reference, lookup(nations, national_reference, (None, ""))[1])
        row.update(employment_fields(club[0], STAFF_JOB_NAMES.get(item[40], f"job_{item[40]}"), national_name))
        row.update(dict(zip(PERSONALITY_NAMES, item[86:94]))); row.update(data["attributes"]); staff_rows.append(row)
    metadata = {
        "source_format": "cm0102_sav", "source_file": path.name,
        "container_type": container_type, "container_version": version,
        "game_year": game_year, "game_day": game_day, "player_count": len(rows), "staff_count": len(staff_rows),
    }
    return metadata, rows, staff_rows, club_rows


def detect_format(path: Path) -> str:
    with path.open("rb") as stream:
        head = stream.read(12)
    if head[:2] == b"\x1f\x8b":
        return "boss0102"
    if len(head) >= 4 and struct.unpack_from("<I", head)[0] in (3, 4):
        return "cm0102_sav"
    raise ValueError("Unrecognized save format")


def import_save(source: Path, output: Path) -> dict:
    source = source.resolve()
    output = output.resolve()
    source_format = detect_format(source)
    metadata, rows, staff_rows, club_rows = load_boss_full(source) if source_format == "boss0102" else load_cm0102_full(source)
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_name(f".{output.name}.tmp")
    if temporary.exists():
        temporary.unlink()
    connection = sqlite3.connect(temporary)
    try:
        initialise(connection)
        insert_metadata(connection, metadata)
        for offset in range(0, len(rows), 5000):
            insert_players(connection, rows[offset:offset + 5000])
        for offset in range(0, len(staff_rows), 5000):
            insert_staff(connection, staff_rows[offset:offset + 5000])
        for offset in range(0, len(club_rows), 5000):
            insert_clubs(connection, club_rows[offset:offset + 5000])
        finish(connection)
    finally:
        connection.close()
    os.replace(temporary, output)
    return metadata
