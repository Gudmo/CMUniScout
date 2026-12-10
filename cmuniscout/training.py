"""Conservative, player-specific CM 01/02 training schedule suggestions."""
from __future__ import annotations

from .ratings import ROLE_LABELS, ROLE_WEIGHTS


TRAINABLE = {
    "Fitness": ("acceleration", "agility", "jumping", "pace", "stamina", "strength", "reflexes", "natural_fitness"),
    "Tactics": ("decisions", "marking", "off_the_ball", "positioning", "teamwork"),
    "Shooting": ("finishing", "long_shots", "penalties"),
    "Skills": ("crossing", "dribbling", "heading", "passing", "tackling", "technique", "free_kicks", "corners", "throw_ins"),
    "Goalkeeping": ("handling", "one_on_ones"),
}

HOLD = {"Fitness": "Medium", "Tactics": "Medium", "Shooting": "Medium", "Skills": "Medium", "Goalkeeping": "None"}
KEEPER = {"Fitness": "Medium", "Tactics": "Medium", "Shooting": "None", "Skills": "None", "Goalkeeping": "Intensive"}
PUSH = {
    "Tactics": {"Fitness": "Medium", "Tactics": "Intensive", "Shooting": "None", "Skills": "Medium", "Goalkeeping": "None"},
    "Skills": {"Fitness": "Medium", "Tactics": "Medium", "Shooting": "Light", "Skills": "Intensive", "Goalkeeping": "None"},
    "Shooting": {"Fitness": "Medium", "Tactics": "Medium", "Shooting": "Intensive", "Skills": "Light", "Goalkeeping": "None"},
}


def _gain_cap(determination: int) -> int:
    if determination >= 18:
        return 3
    if determination >= 12:
        return 2
    if determination >= 6:
        return 1
    return 0


def _opportunities(player: dict, role: str) -> dict[str, list[tuple[str, int, int]]]:
    weights = ROLE_WEIGHTS[role]
    cap = _gain_cap(player.get("determination") or 0)
    result = {}
    for category, fields in TRAINABLE.items():
        entries = []
        for field in fields:
            value = player.get(field)
            weight = weights.get(field, 0)
            if weight > 0 and isinstance(value, (int, float)) and value < 20:
                gain = min(cap, 20 - value)
                if gain:
                    entries.append((field, weight * gain, value))
        result[category] = sorted(entries, key=lambda item: (-item[1], item[0]))
    return result


def recommend_training(player: dict) -> dict:
    """Suggest copyable settings, not a prediction of future attribute gains."""
    role = player.get("scout_role")
    if role not in ROLE_WEIGHTS:
        role = "m"
    opportunities = _opportunities(player, role)
    determination = player.get("determination") or 0
    professionalism = player.get("professionalism") or 0
    age = player.get("age") or 0
    natural_fitness = player.get("natural_fitness") or 0
    injury_proneness = player.get("injury_proneness") or 0

    if role == "gk":
        focus, name, levels, workload = "Goalkeeping", "Goalkeeper", KEEPER, 69
        reason = "Goalkeeping trains Handling and One on Ones; Fitness and Tactics at Medium also protect key keeper attributes."
    else:
        focus = max(("Tactics", "Skills", "Shooting"), key=lambda category: sum(item[1] for item in opportunities[category]))
        focus_gain = sum(item[1] for item in opportunities[focus])
        meaningful_gain = focus_gain >= sum(ROLE_WEIGHTS[role].values()) / 10
        safe_to_push = (determination >= 12 and professionalism >= 15 and 0 < age < 30
                        and natural_fitness >= 10 and injury_proneness <= 14
                        and meaningful_gain)
        if safe_to_push:
            name, levels = f"Push {focus}", PUSH[focus]
            workload = 69 if focus == "Tactics" else 74
            reason = f"{focus} has the most role-weighted room to improve for this {ROLE_LABELS[role].lower()}."
        else:
            name, levels, workload = "Hold (General)", HOLD, 68
            if determination < 12:
                reason = "Determination limits the gain from an intensive focus; a balanced schedule maintains all outfield groups."
            elif professionalism < 15:
                reason = "A balanced schedule avoids leaving other groups at Light or None while Professionalism is below 15."
            elif natural_fitness < 10 or injury_proneness > 14:
                reason = "A balanced workload is safer given Natural Fitness or Injury Proneness."
            elif age >= 30:
                reason = "A balanced schedule is more suitable at this age than a concentrated push."
            else:
                reason = "The trainable attributes in this role have little room to rise; maintain them with a balanced schedule."

    top = opportunities[focus][:3]
    return {
        "name": name,
        "role": ROLE_LABELS[role],
        "focus": focus,
        "levels": levels,
        "workload": workload,
        "reason": reason,
        "opportunities": [{"attribute": field, "current": value} for field, _, value in top],
        "new_position": "None",
        "new_side": "None",
    }
