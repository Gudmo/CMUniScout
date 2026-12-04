import gzip
import json
import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path

from cmuniscout.database import initialise, insert_players
from cmuniscout.importers import load_boss
from cmuniscout.search_data import cm_date, contract_fields, NATION_REGIONS, EU_ELIGIBLE
from cmuniscout.server import build_filter


class AdvancedSearchTests(unittest.TestCase):
    def test_regions_and_game_eligibility(self):
        self.assertEqual(NATION_REGIONS[61], "UK & Ireland")
        self.assertEqual(NATION_REGIONS[139], "Scandinavia")
        self.assertEqual(NATION_REGIONS[70], "West Europe")
        self.assertEqual(NATION_REGIONS[149], "East Europe")
        self.assertIn(139, EU_ELIGIBLE)  # Game eligibility includes Norway.
        self.assertNotIn(27, EU_ELIGIBLE)

    def test_contract_dates_flags_and_independent_listings(self):
        today = date(2005, 8, 23)
        self.assertEqual(cm_date(2004, 59), date(2004, 2, 29))
        self.assertIsNone(cm_date(2005, 365))
        fields = contract_fields(today, today, 11, 7, [2, 1, 0, 2], 100000)
        self.assertEqual(fields["contract_expired"], 1)
        self.assertEqual(fields["contract_expiring"], 0)
        self.assertEqual(fields["transfer_listed"], 1)
        self.assertEqual(fields["loan_listed"], 1)
        self.assertEqual(fields["squad_status"], "Not needed")
        fields = contract_fields(date(2006, 8, 23), today, 8, 2, [], 0)
        self.assertEqual(fields["contract_expiring"], 1)
        self.assertEqual(fields["transfer_listed"], 1)  # Listed by request.
        self.assertEqual(fields["loan_listed"], 0)
        self.assertIsNone(contract_fields(None, today, None, None, None, None)["contract_expired"])

    def test_combined_search_dual_nationality_and_clause_filters(self):
        with sqlite3.connect(":memory:") as db:
            initialise(db)
            good = {"name": "Match", "nation": "Brazil", "second_nation": "England", "nation_region": "South America", "second_nation_region": "UK & Ireland", "based_nation": "Norway", "based_region": "Scandinavia", "is_eu": 1, "contract_expiring": 1, "contract_expired": 0, "transfer_listed": 1, "loan_listed": 1, "transfer_arranged": 0, "clause_relegation": 2, "release_fee": 50000, "squad_status": "Backup", "market_value": 10000, "wage": 500}
            insert_players(db, [good, {**good, "name": "Arranged", "transfer_arranged": 1}, {"name": "Unknown"}])
            params = {"nation": ["England"], "region": ["UK & Ireland"], "based_region": ["Scandinavia"], "based_nation": ["Norway"], "eu_national": ["1"], "exclude_arranged": ["1"], "contract_status": ["expiring"], "transfer_status": ["loan"], "clause_relegation": ["active"], "release_fee_max": ["50000"], "value_min": ["5000"], "wage_min": ["400"], "squad_status": ["Backup"]}
            where, values = build_filter(params)
            self.assertEqual(db.execute("SELECT name FROM players" + where, values).fetchall(), [("Match",)])
            where, values = build_filter({"clause_relegation": ["invalid; DROP TABLE players"]})
            self.assertEqual(db.execute("SELECT COUNT(*) FROM players" + where, values).fetchone()[0], 3)

    def test_boss_contracts_future_moves_and_second_nationality(self):
        day = (date(2005, 8, 23) - date(1970, 1, 1)).days
        people = {str(i): {"id": i, "first": f"Player {i}", "nation": 27, "second_nation": 61, "club": 10, "job": "player", "player": {}, "contract": {"end": day + 10, "flags": 11, "status": 4, "clauses": [0, 1, 0, 2, 0], "clauseFee": 50000, "leaving": 0}} for i in range(1, 5)}
        deals = {str(i): {"player": i, "status": status, "date": day + 5, "loan": loan} for i, status, loan in [(1, 19, False), (2, 20, False), (3, 7, False), (4, 19, True)]}
        bundle = {"format": "boss0102-save-bundle", "gameDate": day * 86400000, "blocks": {'e:["people"]:0': [1, json.dumps(people)], 'e:["clubs"]:0': [1, json.dumps({"10": {"id": 10, "name": "Club", "nation": 139}})], 'e:["market","deals"]:0': [1, json.dumps(deals)]}}
        with tempfile.TemporaryDirectory() as td:
            source = Path(td) / "test.boss0102"
            with gzip.open(source, "wt", encoding="utf-8") as stream:
                json.dump(bundle, stream)
            _, players, _ = load_boss(source)
        self.assertEqual([p["transfer_arranged"] for p in players], [1, 0, 0, 0])
        self.assertEqual(players[0]["based_region"], "Scandinavia")
        self.assertEqual(players[0]["is_eu"], 1)
        self.assertEqual(players[0]["second_nation"], "England")
        self.assertEqual(players[0]["contract_end_date"], "2005-09-02")
        self.assertEqual(players[0]["contract_expiring"], 1)


if __name__ == "__main__":
    unittest.main()
