from __future__ import annotations

ATTRIBUTE_NAMES = (
    "acceleration", "aggression", "agility", "anticipation", "balance",
    "bravery", "consistency", "corners", "crossing", "decisions",
    "dirtiness", "dribbling", "finishing", "flair", "free_kicks",
    "handling", "heading", "important_matches", "injury_proneness",
    "jumping", "leadership", "left_foot", "long_shots", "marking",
    "off_the_ball", "natural_fitness", "one_on_ones", "pace", "passing",
    "penalties", "positioning", "reflexes", "right_foot", "stamina",
    "strength", "tackling", "teamwork", "technique", "throw_ins",
    "versatility", "vision", "work_rate",
)

POSITION_NAMES = (
    "goalkeeper", "sweeper", "defender", "defensive_midfielder",
    "midfielder", "attacking_midfielder", "attacker", "wing_back",
    "right_side", "left_side", "central", "free_role",
)

PERSONALITY_NAMES = (
    "adaptability", "ambition", "determination", "loyalty", "pressure",
    "professionalism", "sportsmanship", "temperament",
)

STAFF_ATTRIBUTE_NAMES = (
    "attacking", "business", "coaching", "coaching_goalkeepers",
    "coaching_technique", "directness", "discipline", "free_roles",
    "interference", "judgement", "judging_potential", "man_handling",
    "staff_marking", "motivating", "offside", "patience", "physiotherapy",
    "pressing", "resources", "tactics", "youngsters",
)

# CM 01/02 TStaff.JobForClub values. Codes 7 and 14 are uncommon/legacy
# classifications retained with explicit labels rather than hidden.
STAFF_JOB_NAMES = {
    0: "unemployed", 1: "managing_director", 2: "chairman",
    3: "general_manager", 4: "director_of_football", 5: "manager",
    6: "assistant_manager", 7: "staff", 8: "coach", 9: "scout",
    10: "physio", 11: "player_manager", 12: "player_assistant_manager",
    13: "player_coach", 14: "player_staff", 15: "player",
    17: "retired_player",
}


def short_position(values: dict[str, int]) -> str:
    roles: list[str] = []
    if values.get("goalkeeper", 0) > 14:
        roles.append("GK")
    if values.get("sweeper", 0) > 14:
        roles.append("SW")
    if values.get("defender", 0) > 14:
        roles.append("D")
    if values.get("defensive_midfielder", 0) > 14:
        roles.append("DM")
    midfield = values.get("midfielder", 0)
    defensive = values.get("defensive_midfielder", 0)
    attacking = values.get("attacking_midfielder", 0)
    attacker = values.get("attacker", 0)
    if midfield > 14 and defensive <= 14 and attacking <= 14:
        roles.append("M")
    # The legacy CM Scout formatter also treated WingBack as AM. A player
    # can have WB 20 and AM 1, so AM must require actual AM proficiency.
    if attacking > 14 and defensive <= 14 and (attacker <= 14 or midfield > 14):
        roles.append("AM")
    if attacker > 14:
        wide_or_free = any(values.get(key, 0) > 14 for key in ("attacking_midfielder", "left_side", "right_side", "free_role"))
        roles.append("F" if wide_or_free else "S")
    if not roles and values.get("wing_back", 0) > 14:
        roles.append("WB")
    result = "/".join(roles)
    if values.get("goalkeeper", 0) < 15:
        sides = "".join(
            code for key, code in (("right_side", "R"), ("left_side", "L"), ("central", "C"))
            if values.get(key, 0) > 14
        )
        if sides:
            result = f"{result} {sides}".strip()
    return result
