import unittest

from cmuniscout.training import recommend_training


def player(**changes):
    base = dict.fromkeys((
        "acceleration", "agility", "jumping", "pace", "stamina", "strength", "reflexes", "natural_fitness",
        "decisions", "marking", "off_the_ball", "positioning", "teamwork", "finishing", "long_shots",
        "penalties", "crossing", "dribbling", "heading", "passing", "tackling", "technique", "free_kicks",
        "corners", "throw_ins", "handling", "one_on_ones",
    ), 20)
    base.update(scout_role="a", age=21, determination=18, professionalism=18,
                injury_proneness=3, current_ability=100, potential_ability=200)
    base.update(changes)
    return base


class TrainingTests(unittest.TestCase):
    def test_forward_with_shooting_gap_gets_shooting_focus(self):
        plan = recommend_training(player(finishing=8, long_shots=7))
        self.assertEqual(plan["name"], "Push Shooting")
        self.assertEqual(plan["levels"], dict(Fitness="Medium", Tactics="Medium", Shooting="Intensive", Skills="Light", Goalkeeping="None"))
        self.assertEqual(plan["workload"], 74)
        self.assertEqual(plan["opportunities"][0], {"attribute": "finishing", "current": 8})
        self.assertEqual(plan["new_position"], "None")

    def test_defender_with_tactical_gap_gets_tactics_focus(self):
        plan = recommend_training(player(scout_role="d", marking=5, positioning=6))
        self.assertEqual(plan["name"], "Push Tactics")
        self.assertEqual(plan["workload"], 69)

    def test_low_determination_or_fragility_favours_hold(self):
        for changes in ({"determination": 8}, {"professionalism": 10},
                        {"natural_fitness": 8}, {"injury_proneness": 17}, {"age": 32}):
            with self.subTest(changes=changes):
                plan = recommend_training(player(finishing=8, **changes))
                self.assertEqual(plan["name"], "Hold (General)")
                self.assertEqual(plan["levels"]["Shooting"], "Medium")

    def test_keeper_gets_keeper_work_with_fitness_and_tactics(self):
        plan = recommend_training(player(scout_role="gk", handling=10, one_on_ones=12))
        self.assertEqual(plan["name"], "Goalkeeper")
        self.assertEqual(plan["levels"], dict(Fitness="Medium", Tactics="Medium", Shooting="None", Skills="None", Goalkeeping="Intensive"))
        self.assertEqual(plan["opportunities"][0], {"attribute": "handling", "current": 10})

    def test_ca_and_pa_do_not_change_schedule(self):
        baseline = recommend_training(player(finishing=8))
        advanced = recommend_training(player(finishing=8, current_ability=180, potential_ability=180))
        self.assertEqual(baseline, advanced)

    def test_one_small_role_weighted_gap_does_not_trigger_push(self):
        plan = recommend_training(player(scout_role="w", heading=10))
        self.assertEqual(plan["name"], "Hold (General)")


if __name__ == "__main__":
    unittest.main()
