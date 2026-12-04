"""Transparent attribute-based estimates, not the game's staff star formula."""

JOB_WEIGHTS = {
    "manager": {"tactics": 4, "man_handling": 3, "motivating": 3, "judgement": 2, "discipline": 2, "coaching": 1},
    "assistant_manager": {"judgement": 3, "tactics": 3, "man_handling": 2, "motivating": 2, "coaching": 2, "discipline": 1},
    "coach": {"coaching": 5, "tactics": 2, "motivating": 2, "discipline": 1, "youngsters": 1, "man_handling": 1},
    "goalkeeping_coach": {"coaching_goalkeepers": 6, "motivating": 2, "discipline": 1, "youngsters": 1, "man_handling": 1},
    "scout": {"judgement": 5, "judging_potential": 5, "adaptability": 1, "determination": 1},
    "physio": {"physiotherapy": 1},
    "director_of_football": {"judgement": 4, "judging_potential": 3, "business": 2, "man_handling": 1},
    "chairman": {"business": 3, "resources": 2},
    "managing_director": {"business": 3, "resources": 2, "man_handling": 1},
    "general_manager": {"business": 3, "man_handling": 2, "judgement": 1},
}
JOB_ALIASES = {"player_manager": "manager", "player_assistant_manager": "assistant_manager", "player_coach": "coach"}


def job_rating(staff, role=None):
    """Weighted 1–20 attributes as a percentage; unknown attributes stay unknown."""
    job = role or JOB_ALIASES.get(staff.get("job"), staff.get("job"))
    if not role and job == "unemployed" and staff.get("national_job") in JOB_WEIGHTS:
        job = staff["national_job"]
    roles = list(JOB_WEIGHTS)[:6] if job == "unemployed" else [job]
    candidates = []
    for role in roles:
        weights = JOB_WEIGHTS.get(role)
        if not weights or any(not isinstance(staff.get(key), (int, float)) or not 1 <= staff[key] <= 20 for key in weights):
            continue
        score = sum(staff[key] * weight for key, weight in weights.items()) / (20 * sum(weights.values())) * 100
        candidates.append((score, role))
    if not candidates:
        return {"job_rating": None, "job_rating_role": None}
    score, role = max(candidates, key=lambda item: item[0])
    return {"job_rating": round(score, 2), "job_rating_role": role}


def rating_sql(role):
    """Allowlisted SQL equivalent for sorting the complete result set by role."""
    weights = JOB_WEIGHTS[role]
    valid = " AND ".join(f'"{key}" BETWEEN 1 AND 20' for key in weights)
    weighted = " + ".join(f'"{key}" * {weight}' for key, weight in weights.items())
    return f'CASE WHEN {valid} THEN ROUND(({weighted}) * 100.0 / {20 * sum(weights.values())}, 2) END'
