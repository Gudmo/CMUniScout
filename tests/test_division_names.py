import json
import tempfile
import unittest
from pathlib import Path

from cmuniscout.database import connect, initialise, insert_players, insert_staff
from cmuniscout.importers import division_name, boss_division_names
from cmuniscout.server import refresh_division_names


class DivisionNameTests(unittest.TestCase):
    def test_reference_names_and_zero_identifier(self):
        self.assertEqual(division_name(65), 'Brazilian National First Division')
        self.assertEqual(division_name(7), 'FA Premier League')
        self.assertTrue(division_name(0))
        self.assertFalse(division_name(0).isdigit())
        self.assertEqual(division_name(None), '')
        self.assertEqual(division_name(-1), '')
        self.assertEqual(division_name(999999), 'Unknown division (999999)')

    def test_save_names_override_reference_for_loaded_and_hidden_leagues(self):
        blocks = {}
        for key, identifier, name in [('g:["leagues"]', 7, 'Custom Premier League'), ('g:["hiddenLeagues"]', 14, 'Custom Hidden League')]:
            blocks[key] = [1, json.dumps({key: {'$m': [[identifier, {'id': identifier, 'name': name}]]}})]
        names = boss_division_names(blocks)
        self.assertEqual(division_name(7, names), 'Custom Premier League')
        self.assertEqual(division_name(14, names), 'Custom Hidden League')
        self.assertEqual(division_name(65, names), 'Brazilian National First Division')

    def test_legacy_players_and_staff_are_repaired_without_overwriting_custom_names(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / 'divisions.sqlite'
            with connect(database) as db:
                initialise(db)
                rows = [{'name': 'Numeric', 'division_id': 65, 'division': '65'}, {'name': 'Custom', 'division_id': 7, 'division': 'Custom League'}, {'name': 'Zero', 'division_id': 0, 'division': ''}]
                insert_players(db, rows)
                insert_staff(db, [{'name': 'Legacy staff', 'division': '65'}])
            refresh_division_names(database)
            refresh_division_names(database)
            with connect(database) as db:
                players = dict(db.execute('SELECT name,division FROM players'))
                self.assertEqual(players['Numeric'], 'Brazilian National First Division')
                self.assertEqual(players['Custom'], 'Custom League')
                self.assertTrue(players['Zero'])
                self.assertEqual(db.execute('SELECT division FROM staff').fetchone()[0], 'Brazilian National First Division')
