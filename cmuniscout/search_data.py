"""Search geography from the supplied CM01/02 nation table, not modern borders."""
from datetime import date, timedelta

REGION_NAMES = {
    1: "Africa (Sub-Saharan)", 2: "Asia", 3: "Caribbean",
    4: "Central America", 5: "West Europe", 6: "East Europe",
    7: "Middle East", 8: "North Africa", 9: "North America",
    10: "Oceania", 11: "Scandinavia", 12: "South America",
    13: "South Europe", 14: "UK & Ireland",
}
REGION_IDS = {
    1: [5,21,26,31,32,35,37,39,40,45,54,62,63,65,71,72,75,80,81,96,101,107,108,114,115,118,120,121,127,130,136,137,153,156,159,162,163,164,169,170,177,179,185,188,199,211,212],
    2: [0,16,23,29,34,42,43,78,86,89,90,98,100,103,104,113,116,117,124,128,131,138,141,148,165,171,173,184,186,193,202,205],
    3: [6,7,10,14,17,22,28,38,49,55,77,83,97,125,132,151,174,175,176,190,194,198],
    4: [20,47,60,79,85,122,135,143],
    5: [4,12,19,70,74,84,95,110,112,150,158,172,181],
    6: [1,9,13,18,25,30,48,51,64,66,73,87,105,111,123,149,154,155,166,167,200,209],
    7: [15,91,92,99,102,106,140,142,152,160,182,195,208],
    8: [2,59,109,126,191], 9: [36,196],
    10: [3,11,46,68,133,134,144,157,168,183,189,203],
    11: [53,67,69,88,139,180],
    12: [8,24,27,41,44,58,82,145,147,178,201,204],
    13: [50,76,94,119,192], 14: [61,93,129,161,207],
}
NATION_REGIONS = {nation: REGION_NAMES[region] for region, nations in REGION_IDS.items() for nation in nations}
# GroupMembership == 2 in the supplied game's nation.dat. Includes EEA and
# other game-eligible nations; this deliberately is not a current EU roster.
EU_ELIGIBLE = {4,12,19,53,61,67,69,70,74,76,84,88,93,95,110,112,129,139,150,158,161,172,180,207}
SQUAD_STATUS = {0: "Uncertain", 1: "Indispensable", 2: "Important first team", 3: "Squad rotation", 4: "Backup", 5: "Hot prospect", 6: "Decent young player", 7: "Not needed", 8: "On trial"}
SEARCH_COLUMNS = {
    "second_nation": "TEXT", "nation_region": "TEXT", "second_nation_region": "TEXT",
    "based_nation": "TEXT", "based_region": "TEXT", "is_eu": "INTEGER",
    "contract_end_date": "TEXT", "contract_expired": "INTEGER", "contract_expiring": "INTEGER",
    "transfer_listed": "INTEGER", "loan_listed": "INTEGER", "transfer_arranged": "INTEGER",
    "transfer_listed_by_club": "INTEGER", "transfer_listed_by_request": "INTEGER",
    "leaving_bosman": "INTEGER", "squad_status": "TEXT", "release_fee": "INTEGER",
    "clause_non_promotion": "INTEGER", "clause_minimum_fee": "INTEGER",
    "clause_non_playing": "INTEGER", "clause_relegation": "INTEGER",
}


def cm_date(year, day):
    if not isinstance(year, int) or year < 1 or not isinstance(day, int) or not 0 <= day <= 365:
        return None
    try:
        result = date(year, 1, 1) + timedelta(days=day)
        return result if result.year == year else None
    except (ValueError, OverflowError):
        return None


def contract_fields(end, today, flags, squad, clauses, fee, arranged=False, bosman=False, has_contract=True):
    """Normalize verified CM contract flags; preserve unknown contract dates."""
    result = {
        "contract_end_date": end.isoformat() if end else None,
        "contract_expired": int(end <= today) if end and today else None,
        "contract_expiring": int(today < end <= today + timedelta(days=365)) if end and today else None,
        "transfer_listed": int(bool(flags & 9)) if flags is not None else None,
        "transfer_listed_by_club": int(bool(flags & 1)) if flags is not None else None,
        "transfer_listed_by_request": int(bool(flags & 8)) if flags is not None else None,
        "loan_listed": int(bool(flags & 2)) if flags is not None else None,
        "transfer_arranged": int(bool(arranged)), "leaving_bosman": int(bool(bosman)),
        "squad_status": SQUAD_STATUS.get(squad, ""), "release_fee": fee if has_contract else None,
    }
    for index, name in enumerate(("non_promotion", "minimum_fee", "non_playing", "relegation")):
        result[f"clause_{name}"] = clauses[index] if clauses and index < len(clauses) else None
    return result
