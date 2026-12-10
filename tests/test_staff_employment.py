import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
from threading import Thread
from urllib.request import urlopen

from cmuniscout.database import connect, initialise, insert_staff
from cmuniscout.model import STAFF_ATTRIBUTE_NAMES, PERSONALITY_NAMES
from cmuniscout.server import ScoutHandler
from cmuniscout.staff_employment import employment_fields
from cmuniscout.staff_ratings import job_rating, JOB_WEIGHTS, rating_sql


class StaffEmploymentTests(unittest.TestCase):
    def test_club_and_national_employers_are_independent_of_recorded_job(self):
        self.assertEqual(employment_fields(None, 'manager', 'Algeria')['is_unemployed'], 0)
        self.assertEqual(employment_fields(123, 'unemployed')['is_unemployed'], 0)
        self.assertEqual(employment_fields(None, 'unemployed')['is_unemployed'], 1)
        self.assertEqual(employment_fields(None, 'player')['is_unemployed'], 1)
        self.assertEqual(employment_fields(None, 'manager')['is_unemployed'], 0)

    def test_selected_role_sql_matches_attribute_rating(self):
        attrs = dict.fromkeys((*STAFF_ATTRIBUTE_NAMES, *PERSONALITY_NAMES), 13)
        attrs.update(judgement=19, judging_potential=17, adaptability=9, determination=12)
        with sqlite3.connect(':memory:') as db:
            initialise(db)
            insert_staff(db, [{**attrs, 'name': 'Candidate', 'job': 'unemployed'}])
            for role in JOB_WEIGHTS:
                with self.subTest(role=role):
                    value = db.execute('SELECT ' + rating_sql(role) + ' FROM staff').fetchone()[0]
                    self.assertAlmostEqual(value, job_rating(attrs, role)['job_rating'], places=2)
        self.assertEqual(job_rating({**attrs, 'job': 'unemployed', 'national_job': 'manager'})['job_rating_role'], 'manager')

    def test_unemployed_scout_candidates_exclude_national_manager_and_sort_by_selected_role(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / 'staff.sqlite'
            attrs = dict.fromkeys((*STAFF_ATTRIBUTE_NAMES, *PERSONALITY_NAMES), 20)
            rows = [
                {**attrs, 'name': 'Free Scout', 'job': 'scout'},
                {**dict.fromkeys(attrs, 5), 'physiotherapy': 20, 'name': 'Generic candidate', 'job': 'unemployed'},
                {**attrs, 'name': 'National manager', 'job': 'unemployed', 'national_job': 'manager', 'national_team': 'Algeria'},
                {**attrs, 'name': 'Club scout with missing name', 'job': 'scout', 'club_id': 20, 'club': ''},
                {**attrs, 'name': 'Retired scout', 'job': 'scout', 'is_retired': 1},
            ]
            with connect(database) as db:
                initialise(db);insert_staff(db, rows)
            handler = object.__new__(ScoutHandler);handler.database_path = database
            results = [];handler.send_json = results.append
            handler.staff({'unemployed': ['1'], 'job': ['scout']})
            self.assertEqual([row['name'] for row in results[-1]['staff']], ['Free Scout'])
            handler.staff({'unemployed': ['1'], 'rate_role': ['scout'], 'sort': ['job_rating'], 'dir': ['desc']})
            result = results[-1]['staff']
            self.assertEqual([row['name'] for row in result], ['Free Scout', 'Generic candidate'])
            self.assertEqual([row['job_rating'] for row in result], [100, 25])
            self.assertTrue(all(row['job_rating_role'] == 'scout' for row in result))
            self.assertTrue(all('judgement' in row and 'judging_potential' in row for row in result))
            handler.staff({'job': ['unemployed']})  # Old links use the employment filter.
            self.assertEqual(results[-1]['total'], 2)
            cls = type('EmploymentHandler', (ScoutHandler,), {'database_path': database})
            server = ThreadingHTTPServer(('127.0.0.1', 0), cls)
            thread = Thread(target=server.serve_forever, daemon=True);thread.start()
            try:
                with urlopen(f'http://127.0.0.1:{server.server_port}/api/staff/2?rate_role=scout', timeout=5) as response:
                    detail = json.load(response)
                self.assertEqual(detail['job_rating'], 25)
                self.assertTrue(detail['rating_role_override'])
                self.assertEqual(detail['job_rating_weights'], JOB_WEIGHTS['scout'])
            finally:
                server.shutdown();server.server_close();thread.join()
