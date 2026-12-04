"""Staff employment is independent of their recorded club job or skill ratings."""
def employment_fields(club_id, national_job=None, national_team=""):
    national_staff = bool(national_job and national_job not in {"unemployed", "player", "retired_player"})
    club_employed = isinstance(club_id, int) and club_id >= 0
    return {
        "national_job": national_job or "unemployed",
        "national_team": national_team if national_staff else "",
        "is_unemployed": int(not club_employed and not national_staff),
    }
