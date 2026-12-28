import unittest

from cmuniscout.importers import _potential_scout_ratings, _project_boss_player_attributes, _relative_high, _relative_low, _staff_attribute_value
from cmuniscout.model import ATTRIBUTE_NAMES, PERSONALITY_NAMES, POSITION_NAMES, STAFF_ATTRIBUTE_NAMES, short_position
from cmuniscout.nations import NATION_NAMES, nation_name
from cmuniscout.ratings import calculate_ratings
from cmuniscout.server import build_filter
from cmuniscout.server import ensure_regen_columns, refresh_position_labels, ScoutHandler
import sqlite3
import tempfile
import gzip
import json
from pathlib import Path
from cmuniscout.database import initialise, insert_staff, insert_players, connect
from cmuniscout.importers import load_boss
from cmuniscout.staff_ratings import job_rating
from cmuniscout.server import refresh_staff_ratings


class ModelTests(unittest.TestCase):
    def test_boss_import_preserves_completed_retirement_not_just_planned_retirement(self):
        people = {
            "1": {"id": 1, "first": "Retired scout", "job": "scout", "retired": 12977, "retiring": True, "staff": {}},
            "2": {"id": 2, "first": "Still working", "job": "coach", "retiring": True, "staff": {}},
            "3": {"id": 3, "first": "Active", "job": "scout", "staff": {}},
        }
        bundle = {"format": "boss0102-save-bundle", "blocks": {'e:["people"]:0': [1, json.dumps(people)]}}
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "staff.boss0102"
            with gzip.open(source, "wt", encoding="utf-8") as stream:
                json.dump(bundle, stream)
            _, _, staff = load_boss(source)
        self.assertEqual([row["is_retired"] for row in staff], [1, 0, 0])

    def test_staff_job_ratings_are_role_specific_and_attribute_based(self):
        base = dict.fromkeys((*STAFF_ATTRIBUTE_NAMES, *PERSONALITY_NAMES), 10)
        self.assertEqual(job_rating({**base, "job": "coach"})["job_rating"], 50)
        physio = {**base, "job": "physio", "physiotherapy": 20, "current_ability": 32}
        self.assertEqual(job_rating(physio)["job_rating"], 100)
        self.assertEqual(job_rating({**physio, "current_ability": 200}), job_rating(physio))
        self.assertEqual(job_rating({"job": "physio", "physiotherapy": None})["job_rating"], None)
        self.assertEqual(job_rating({**base, "job": "retired_player"})["job_rating"], None)
        best = job_rating({**physio, "job": "unemployed"})
        self.assertEqual(best, {"job_rating": 100, "job_rating_role": "physio"})
        self.assertEqual(job_rating({**base, "job": "player_coach"}), job_rating({**base, "job": "coach"}))

    def test_job_rating_sort_and_cache_refresh(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "ratings.sqlite"
            with connect(database) as db:
                initialise(db)
                insert_staff(db, [{"name": "Weak", "job": "physio", "physiotherapy": 5}, {"name": "Strong", "job": "physio", "physiotherapy": 20}])
                db.execute("ALTER TABLE staff DROP COLUMN job_rating")
                db.execute("ALTER TABLE staff DROP COLUMN job_rating_role")
            refresh_staff_ratings(database)
            refresh_staff_ratings(database)
            handler = object.__new__(ScoutHandler)
            handler.database_path = database
            result = []
            handler.send_json = result.append
            handler.staff({"sort": ["job_rating"], "dir": ["desc"]})
            self.assertEqual([r["name"] for r in result[-1]["staff"]], ["Strong", "Weak"])
            self.assertEqual(result[-1]["staff"][0]["job_rating"], 100)

    def test_search_sorting_uses_selected_header_direction_and_stable_ties(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "sort.sqlite"
            with connect(database) as db:
                initialise(db)
                rows = [
                    {"name": "alpha", "club": "Zulu", "nation": "England", "job": "scout", "age": 40, "current_ability": 90, "potential_ability": 170, "scout_rating": 60, "potential_scout_rating": 80, "wage": 900, "market_value": 2000},
                    {"name": "Beta", "club": "alpha", "nation": "Brazil", "job": "coach", "age": 25, "current_ability": 150, "potential_ability": 160, "scout_rating": 90, "potential_scout_rating": 95, "wage": 500, "market_value": 5000},
                    {"name": "Unknown", "age": None, "current_ability": None},
                ]
                insert_players(db, rows)
                insert_staff(db, rows)
            handler = object.__new__(ScoutHandler)
            handler.database_path = database
            results = []
            handler.send_json = results.append
            for method, collection in ((handler.players, "players"), (handler.staff, "staff")):
                for field, ascending in (("name", "alpha"), ("club", "Beta"), ("age", "Beta"), ("current_ability", "alpha"), ("potential_ability", "Beta")):
                    with self.subTest(collection=collection, field=field):
                        method({"sort": [field], "dir": ["asc"]})
                        self.assertEqual(results[-1][collection][0]["name"], ascending)
                        method({"sort": [field], "dir": ["desc"]})
                        if field != "name":
                            self.assertEqual(results[-1][collection][-1]["name"], "Unknown")
                method({"sort": ['name; DROP TABLE staff'], "dir": ["desc"]})
                self.assertEqual(results[-1]["total"], 3)
            for field in ("scout_rating", "potential_scout_rating", "market_value"):
                handler.players({"sort": [field], "dir": ["desc"]})
                self.assertEqual(results[-1]["players"][0]["name"], "Beta")

    def test_wing_back_proficiency_does_not_add_attacking_midfielder(self):
        positions = dict.fromkeys(POSITION_NAMES, 1)
        positions.update(defender=20, midfielder=20, right_side=20, wing_back=20, sweeper=10)
        self.assertEqual(short_position(positions), "D/M R")
        positions["attacking_midfielder"] = 14
        self.assertEqual(short_position(positions), "D/M R")
        positions["attacking_midfielder"] = 15
        self.assertEqual(short_position(positions), "D/AM R")

    def test_standalone_wing_back_keeps_meaningful_label(self):
        self.assertEqual(short_position({"wing_back": 20, "right_side": 20}), "WB R")

    def test_position_cache_refresh_updates_old_labels_and_preserves_proficiency(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "test.sqlite"
            with connect(database) as db:
                initialise(db)
                row = {"name": "Eduardo", "position": "D/M/AM R"}
                row.update({f"pos_{key}": 1 for key in POSITION_NAMES})
                row.update(pos_defender=20, pos_midfielder=20, pos_wing_back=20, pos_right_side=20)
                insert_players(db, [row])
            refresh_position_labels(database)
            refresh_position_labels(database)
            with connect(database) as db:
                result = db.execute("SELECT position,pos_wing_back,pos_attacking_midfielder FROM players").fetchone()
                self.assertEqual(tuple(result), ("D/M R", 20, 1))

    def test_boss_regen_uses_explicit_flag_and_resolves_original_name(self):
        people = {
            "1": {"id": 1, "first": "Original", "second": "Player"},
            "2": {"id": 2, "first": "Regen", "regen": True, "from": 1, "player": {}},
            "3": {"id": 3, "first": "Generated", "generated": True, "regenBits": 16, "player": {}},
            "4": {"id": 4, "first": "Unresolved", "regen": True, "from": 999, "player": {}},
        }
        bundle = {"format": "boss0102-save-bundle", "blocks": {'e:["people"]:0': [1, json.dumps(people)]}}
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "test.boss0102"
            with gzip.open(source, "wt", encoding="utf-8") as stream:
                json.dump(bundle, stream)
            _, rows, _ = load_boss(source)
        records = {row["source_id"]: row for row in rows}
        self.assertEqual(records[2]["is_regen"], 1)
        self.assertEqual(records[2]["regen_source_name"], "Original Player")
        self.assertEqual(records[3]["is_regen"], 0)
        self.assertIsNone(records[4]["regen_source_name"])

    def test_staff_search_excludes_retired_jobs_but_keeps_active_former_players(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / 'test.sqlite'
            with connect(database) as db:
                initialise(db)
                insert_staff(db, [
                    {"name": "Retired", "job": "retired_player", "current_ability": 200},
                    {"name": "Jacopo Asara", "job": "scout", "current_ability": 196, "is_retired": 1},
                    {"name": "Tommy Nielsen", "job": "scout", "current_ability": 16, "is_retired": 1},
                    {"name": "Kai Quatmann", "job": "scout", "current_ability": 12, "is_retired": 1},
                    {"name": "Coach", "job": "coach", "current_ability": 150},
                    {"name": "Unemployed", "job": "unemployed", "current_ability": 140},
                ])
            handler = object.__new__(ScoutHandler)
            handler.database_path = database
            results = []
            handler.send_json = results.append
            handler.staff({})
            self.assertEqual(results[-1]["total"], 2)
            self.assertEqual({x["name"] for x in results[-1]["staff"]}, {"Coach", "Unemployed"})
            handler.staff({"job": ["retired_player"]})
            self.assertEqual(results[-1]["total"], 0)
            handler.staff({"unemployed": ["1"]})
            self.assertNotIn("Retired", {x["name"] for x in results[-1]["staff"]})

    def test_regen_filter_excludes_original_and_unknown_status(self):
        with sqlite3.connect(":memory:") as db:
            initialise(db)
            insert_players(db, [{"name": "Regen", "is_regen": 1}, {"name": "Original", "is_regen": 0}, {"name": "Unknown"}])
            where, values = build_filter({"regen": ["1"]})
            self.assertEqual(db.execute(f"SELECT name FROM players{where}", values).fetchall(), [("Regen",)])

    def test_old_cache_regen_migration_preserves_unknown_status_and_existing_values(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "old.sqlite"
            with connect(database) as db:
                db.execute("CREATE TABLE players(id INTEGER PRIMARY KEY, name TEXT)")
                db.execute("INSERT INTO players(name) VALUES ('Original cache record')")
            ensure_regen_columns(database)
            with connect(database) as db:
                self.assertIsNone(db.execute("SELECT is_regen FROM players").fetchone()[0])
                db.execute("UPDATE players SET is_regen=1, regen_source_name='Donor'")
            ensure_regen_columns(database)
            with connect(database) as db:
                self.assertEqual(tuple(db.execute("SELECT is_regen,regen_source_name FROM players").fetchone()), (1, "Donor"))

    def test_binary_field_counts_match_cm_scout_v2(self):
        self.assertEqual(len(ATTRIBUTE_NAMES), 42)
        self.assertEqual(len(POSITION_NAMES), 12)
        self.assertEqual(len(PERSONALITY_NAMES), 8)
        self.assertEqual(len(STAFF_ATTRIBUTE_NAMES), 21)

    def test_position_rendering(self):
        values = {name: 0 for name in POSITION_NAMES}
        values.update(defender=20, defensive_midfielder=20, left_side=20, central=20)
        self.assertEqual(short_position(values), "D/DM LC")

    def test_relative_conversions_are_clamped(self):
        for value in (-128, -50, 0, 20, 127):
            self.assertTrue(1 <= _relative_high(value, 200) <= 20)
            self.assertTrue(1 <= _relative_low(value, 200) <= 20)

    def test_role_ratings(self):
        row = {name: 10 for name in (*ATTRIBUTE_NAMES, *PERSONALITY_NAMES)}
        row["current_ability"] = 100
        positions = {name: 0 for name in POSITION_NAMES}
        positions["defender"] = positions["central"] = 20
        ratings = calculate_ratings(row, positions)
        self.assertEqual(ratings["scout_role"], "d")
        self.assertTrue(0 <= ratings["scout_d"] <= 100)

    def test_boss_pa_projection_anchors_at_current_display_values(self):
        attrs = dict.fromkeys(ATTRIBUTE_NAMES, 10)
        attrs.update(anticipation=16, crossing=14, reflexes=7, vision=20)
        intrinsic = {"anticipation": -24, "crossing": -33, "reflexes": -28, "creativity": 20}
        self.assertEqual(_project_boss_player_attributes(attrs, intrinsic, 146, 146), attrs)
        projected = _project_boss_player_attributes(attrs, intrinsic, 146, 190)
        self.assertEqual(projected["anticipation"], 19)
        self.assertEqual(projected["crossing"], 17)
        self.assertGreaterEqual(projected["reflexes"], attrs["reflexes"])
        self.assertEqual(projected["vision"], 20)

        row = {**attrs, **dict.fromkeys(PERSONALITY_NAMES, 10), "current_ability": 146, "potential_ability": 146}
        positions = dict.fromkeys(POSITION_NAMES, 0)
        positions["midfielder"] = positions["central"] = 20
        current = calculate_ratings(row, positions)
        same_pa = _potential_scout_ratings(row, attrs, intrinsic, positions, boss=True)
        self.assertEqual(same_pa["potential_scout_rating"], current["scout_rating"])
        row["potential_ability"] = 190
        higher_pa = _potential_scout_ratings(row, attrs, intrinsic, positions, boss=True)
        self.assertGreater(higher_pa["potential_scout_rating"], current["scout_rating"])

    def test_repeated_position_filters_use_all_selected_requirements(self):
        where, values = build_filter({"pos": ["defender", "left_side", "central"]})
        self.assertIn('"pos_defender" >= 15 AND "pos_left_side" >= 15', where)
        self.assertIn('AND "pos_central" >= 15', where)
        self.assertEqual(values, [])

    def test_duplicate_position_requirements_are_collapsed(self):
        where, _ = build_filter({"pos": ["defender", "defender"]})
        self.assertEqual(where.count('"pos_defender"'), 1)

    def test_staff_intrinsic_formula_matches_game_examples(self):
        self.assertEqual(_staff_attribute_value(182, 125), 20)
        self.assertEqual(_staff_attribute_value(148, -24), 12)
        self.assertEqual(_staff_attribute_value(148, 16), 18)
        self.assertEqual(_staff_attribute_value(148, -47), 10)

    def test_cm_nation_table_mapping(self):
        self.assertEqual(len(NATION_NAMES), 213)
        self.assertEqual(nation_name(61), "England")
        self.assertEqual(nation_name(139), "Norway")
        self.assertEqual(nation_name(207), "Wales")

    def test_boss_3960_nation_remap_and_unnamed_14_job(self):
        clubs = {"1": {"id": 1, "name": "Arsenal", "nation": 60}, "2": {"id": 2, "name": "AC Milan", "nation": 94}}
        people = {
            "1": {"id": 1, "first": "Alex", "second": "Ferguson", "nation": 160, "job": "manager", "club": 1, "staff": {}},
            "2": {"id": 2, "first": "Gheorghe", "second": "Mihali", "nation": 153, "job": "unnamed_14", "club": 2, "staff": {}},
            "3": {"id": 3, "first": "Taipei", "second": "Player", "nation": 183, "job": "player", "club": 1, "player": {}},
        }
        bundle = {
            "format": "boss0102-save-bundle",
            "blocks": {
                'e:["clubs"]:0': [1, json.dumps(clubs)],
                'e:["people"]:0': [1, json.dumps(people)],
            },
        }
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "legacy3960.boss0102"
            with gzip.open(source, "wt", encoding="utf-8") as stream:
                json.dump(bundle, stream)
            _, players, staff = load_boss(source)
        by_name = {row["name"]: row for row in staff}
        self.assertEqual(by_name["Alex Ferguson"]["nation"], "Scotland")
        self.assertEqual(by_name["Alex Ferguson"]["nation_region"], "UK & Ireland")
        self.assertEqual(by_name["Alex Ferguson"]["based_nation"], "England")
        self.assertEqual(by_name["Alex Ferguson"]["based_region"], "UK & Ireland")
        self.assertEqual(by_name["Gheorghe Mihali"]["nation"], "Romania")
        self.assertEqual(by_name["Gheorghe Mihali"]["based_nation"], "Italy")
        self.assertEqual(by_name["Gheorghe Mihali"]["based_region"], "West Europe")
        self.assertEqual(by_name["Gheorghe Mihali"]["job"], "player_staff")
        self.assertEqual(players[0]["nation"], "Chinese Taipei")
        self.assertEqual(players[0]["based_nation"], "England")

    def test_staff_search_filters_by_region_and_based_region(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "staff_regions.sqlite"
            with connect(database) as db:
                initialise(db)
                insert_staff(db, [
                    {"name": "English in Italy", "job": "coach", "nation": "England", "nation_region": "UK & Ireland", "based_nation": "Italy", "based_region": "South Europe"},
                    {"name": "Italian in England", "job": "scout", "nation": "Italy", "nation_region": "South Europe", "based_nation": "England", "based_region": "UK & Ireland"},
                ])
            handler = object.__new__(ScoutHandler)
            handler.database_path = database
            results = []
            handler.send_json = results.append
            handler.staff({"based_region": ["South Europe"]})
            self.assertEqual([row["name"] for row in results[-1]["staff"]], ["English in Italy"])
            handler.staff({"region": ["South Europe"]})
            self.assertEqual([row["name"] for row in results[-1]["staff"]], ["Italian in England"])
            handler.staff({"based_nation": ["England"]})
            self.assertEqual([row["name"] for row in results[-1]["staff"]], ["Italian in England"])

    def test_boss_club_details_and_team_endpoint(self):
        clubs = {
            "1": {
                "id": 1, "name": "Liverpool", "short": "Liverpool", "nation": 61, "division": 7,
                "last_division": 7, "last_position": 2, "status": 1, "cash": 37000000,
                "stadium": 68, "ownGround": True, "attendance": [50630, 25200, 60000],
                "training": 18, "reputation": 8500, "plc": False, "rivals": [2],
                "chairman": 10, "manager": 11, "favourite_staff": [11],
            },
            "2": {"id": 2, "name": "Everton", "nation": 61},
        }
        stadiums = {"68": {"id": 68, "name": "Anfield", "capacity": 44350, "seating": 44350, "expansion": 50000, "covered": False, "undersoil_heating": True}}
        finance = {"1": {"club": 1, "balance": 50145314, "start": 35880465, "wageBill": 666517, "topWage": 52450, "wageCeiling": 80131, "instalments": 0, "ticketsSold": 24000}}
        board = {"1": {"club": 1, "confidence": 5742, "supporters": 5604, "players": 5265, "staff": 5497, "allowance": 18947562.5, "spend": 1000000}}
        people = {
            "10": {"id": 10, "first": "David", "second": "Moores"},
            "11": {"id": 11, "first": "Gerard", "second": "Houllier", "club": 1, "job": "manager", "staff": {"ca": 160, "pa": 170}},
            "12": {"id": 12, "first": "Michael", "second": "Owen", "club": 1, "job": "player", "value": 25000000, "wage": 50000, "player": {"ca": 175, "pa": 185}},
        }
        bundle = {
            "format": "boss0102-save-bundle",
            "blocks": {
                'e:["clubs"]:0': [1, json.dumps(clubs)],
                'e:["stadiums"]:0': [1, json.dumps(stadiums)],
                'e:["finance"]:0': [1, json.dumps(finance)],
                'e:["board"]:0': [1, json.dumps(board)],
                'e:["people"]:0': [1, json.dumps(people)],
            },
        }
        from cmuniscout.importers import import_save
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "liverpool.boss0102"
            database = Path(directory) / "liverpool.sqlite"
            with gzip.open(source, "wt", encoding="utf-8") as stream:
                json.dump(bundle, stream)
            import_save(source, database)
            with connect(database) as db:
                row = dict(db.execute("SELECT * FROM clubs WHERE name='Liverpool'").fetchone())
        self.assertEqual(row["stadium_name"], "Anfield")
        self.assertEqual(row["stadium_capacity"], 44350)
        self.assertEqual(row["stadium_expansion"], 50000)
        self.assertEqual(row["avg_attendance"], 50630)
        self.assertEqual(row["min_attendance"], 25200)
        self.assertEqual(row["max_attendance"], 60000)
        self.assertEqual(row["balance"], 50145314)
        self.assertEqual(row["transfer_budget"], 17947562)
        self.assertEqual(row["wage_bill"], 666517)
        self.assertEqual(row["training"], 18)
        self.assertEqual(row["chairman"], "David Moores")
        self.assertEqual(row["manager"], "Gerard Houllier")
        self.assertEqual(row["rivals"], "Everton")

    def test_text_search_matches_surnames_multi_word_and_club_substrings(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "search.sqlite"
            with connect(database) as db:
                initialise(db)
                insert_players(db, [
                    {"name": "Ricardo Quaresma", "first_name": "Ricardo", "second_name": "Quaresma", "club": "Sporting"},
                    {"name": "Quaresma", "common_name": "Quaresma", "club": "Boavista"},
                    {"name": "Ronaldinho", "first_name": "Ronaldo", "second_name": "de Assis Moreira", "common_name": "Ronaldinho", "club": "Paris Saint-Germain"},
                    {"name": "David Beckham", "first_name": "David", "second_name": "Beckham", "club": "Manchester United"},
                ])
                insert_staff(db, [
                    {"name": "Alex Ferguson", "club": "Manchester United", "job": "manager"},
                    {"name": "Gerard Houllier", "club": "Liverpool", "job": "manager"},
                ])
            handler = object.__new__(ScoutHandler)
            handler.database_path = database
            results = []
            handler.send_json = results.append
            handler.players({"q": ["quaresma"]})
            self.assertEqual({r["name"] for r in results[-1]["players"]}, {"Ricardo Quaresma", "Quaresma"})
            handler.players({"q": ["ricardo quaresma"]})
            self.assertEqual([r["name"] for r in results[-1]["players"]], ["Ricardo Quaresma"])
            handler.players({"q": ["assis"]})
            self.assertEqual([r["name"] for r in results[-1]["players"]], ["Ronaldinho"])
            handler.players({"q": ["united"]})
            self.assertEqual([r["name"] for r in results[-1]["players"]], ["David Beckham"])
            handler.staff({"q": ["ferguson"]})
            self.assertEqual([r["name"] for r in results[-1]["staff"]], ["Alex Ferguson"])
            handler.staff({"q": ["united"]})
            self.assertEqual([r["name"] for r in results[-1]["staff"]], ["Alex Ferguson"])


if __name__ == "__main__":
    unittest.main()
