from __future__ import annotations


def _weights(spec: str) -> dict[str, int]:
    return {part.split(":")[0]: int(part.split(":")[1]) for part in spec.split()}


ROLE_LABELS = {
    "gk": "Goalkeeper", "d": "Defender", "dm": "Defensive Midfielder",
    "m": "Midfielder", "am": "Attacking Midfielder", "w": "Winger",
    "a": "Attacker",
}

# Exact CM Scout 2.00 weights. A leading ! means that a low attribute is good.
ROLE_WEIGHTS = {
    "gk": _weights("adaptability:3 ambition:5 determination:6 loyalty:4 pressure:6 professionalism:3 sportsmanship:2 temperament:1 _ca:25 acceleration:4 aggression:3 agility:12 anticipation:6 balance:8 bravery:6 consistency:7 decisions:6 handling:20 heading:1 important_matches:4 !injury_proneness:3 jumping:6 leadership:8 left_foot:3 natural_fitness:3 one_on_ones:8 passing:1 positioning:20 reflexes:20 right_foot:3 stamina:1 strength:4 tackling:6 teamwork:4"),
    "d": _weights("adaptability:3 ambition:5 determination:6 loyalty:4 pressure:6 professionalism:3 sportsmanship:2 temperament:5 _ca:25 acceleration:9 aggression:5 anticipation:10 balance:2 bravery:5 consistency:6 crossing:4 decisions:6 !dirtiness:4 heading:9 important_matches:6 !injury_proneness:4 jumping:6 leadership:6 left_foot:5 marking:20 natural_fitness:5 pace:10 passing:7 positioning:20 right_foot:5 stamina:7 strength:6 tackling:20 teamwork:6 versatility:3 work_rate:6"),
    "dm": _weights("adaptability:3 ambition:5 determination:6 loyalty:4 pressure:6 professionalism:3 sportsmanship:2 temperament:5 _ca:25 acceleration:4 aggression:8 anticipation:6 balance:2 bravery:7 consistency:6 crossing:2 decisions:9 !dirtiness:4 heading:8 important_matches:6 !injury_proneness:4 jumping:5 leadership:6 left_foot:5 marking:8 natural_fitness:5 pace:6 passing:12 positioning:18 right_foot:5 stamina:7 strength:6 tackling:13 teamwork:11 versatility:4 work_rate:15"),
    "m": _weights("adaptability:3 ambition:5 determination:6 loyalty:4 pressure:6 professionalism:3 sportsmanship:2 temperament:5 _ca:25 acceleration:7 aggression:3 anticipation:8 balance:2 bravery:3 consistency:6 crossing:5 decisions:7 !dirtiness:2 dribbling:6 finishing:2 flair:5 heading:5 important_matches:6 !injury_proneness:4 jumping:3 leadership:5 left_foot:5 marking:7 off_the_ball:5 natural_fitness:5 pace:6 passing:18 positioning:6 right_foot:5 stamina:7 strength:6 tackling:4 teamwork:10 technique:6 versatility:3 vision:12 work_rate:15"),
    "am": _weights("adaptability:3 ambition:5 determination:6 loyalty:4 pressure:6 professionalism:3 sportsmanship:2 temperament:5 _ca:25 acceleration:7 aggression:5 anticipation:8 balance:2 bravery:3 consistency:6 crossing:7 decisions:9 !dirtiness:1 dribbling:15 finishing:10 flair:7 heading:5 important_matches:6 !injury_proneness:4 jumping:3 leadership:5 left_foot:5 long_shots:11 off_the_ball:10 natural_fitness:5 pace:9 passing:15 right_foot:5 stamina:11 strength:6 teamwork:10 technique:7 versatility:3 vision:15 work_rate:2"),
    "w": _weights("adaptability:3 ambition:5 determination:6 loyalty:4 pressure:6 professionalism:3 sportsmanship:2 temperament:5 _ca:25 acceleration:12 aggression:7 anticipation:6 balance:2 bravery:3 consistency:6 crossing:15 decisions:10 !dirtiness:1 dribbling:20 finishing:7 flair:10 heading:8 important_matches:6 !injury_proneness:4 jumping:5 leadership:3 left_foot:5 off_the_ball:13 natural_fitness:6 pace:9 passing:10 right_foot:5 stamina:11 strength:8 teamwork:7 technique:9 versatility:3 vision:15 work_rate:10"),
    "a": _weights("adaptability:3 ambition:5 determination:6 loyalty:4 pressure:6 professionalism:3 sportsmanship:2 temperament:5 _ca:25 acceleration:14 aggression:7 anticipation:15 balance:2 bravery:3 consistency:5 decisions:5 dribbling:8 finishing:20 flair:9 heading:5 important_matches:6 !injury_proneness:4 jumping:3 leadership:1 left_foot:5 long_shots:7 off_the_ball:10 natural_fitness:4 pace:13 passing:10 right_foot:5 stamina:7 strength:6 teamwork:2 technique:4 versatility:3 vision:3 work_rate:2"),
}


def calculate_role_rating(row: dict, role: str) -> float:
    weights = ROLE_WEIGHTS[role]
    score = 0.0
    for field, weight in weights.items():
        if field == "_ca":
            score += (row.get("current_ability") or 0) / 200 * weight
        elif field.startswith("!"):
            score += (21 - (row.get(field[1:]) or 0)) / 20 * weight
        else:
            score += (row.get(field) or 0) / 20 * weight
    return round(score / sum(weights.values()) * 100, 4)


def calculate_ratings(row: dict, positions: dict[str, int]) -> dict:
    ratings = {role: calculate_role_rating(row, role) for role in ROLE_WEIGHTS}
    eligible = []
    if positions.get("goalkeeper", 0) >= 15: eligible.append("gk")
    if positions.get("defender", 0) >= 15 or positions.get("sweeper", 0) >= 15: eligible.append("d")
    if positions.get("defensive_midfielder", 0) >= 15: eligible.append("dm")
    if positions.get("midfielder", 0) >= 15: eligible.append("m")
    if positions.get("attacking_midfielder", 0) >= 15: eligible.append("am")
    if (
        any(positions.get(key, 0) >= 15 for key in ("midfielder", "attacking_midfielder", "wing_back"))
        and any(positions.get(key, 0) >= 15 for key in ("left_side", "right_side"))
    ): eligible.append("w")
    if positions.get("attacker", 0) >= 15: eligible.append("a")
    best_role = max(eligible, key=ratings.get) if eligible else max(ratings, key=ratings.get)
    return {
        **{f"scout_{role}": value for role, value in ratings.items()},
        "scout_rating": ratings[best_role], "scout_role": best_role,
    }
