import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from http.server import ThreadingHTTPServer
from urllib.request import Request, urlopen
import unittest
from unittest.mock import patch

from cmuniscout.server import ScoutHandler, create_empty_database, serve


class EmptyStartupTests(unittest.TestCase):
    def test_empty_launch_can_open_save_through_existing_picker_upload(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            database = root / "empty.sqlite"
            create_empty_database(database)
            handler = type("EmptyHandler", (ScoutHandler,), {"database_path": database, "static_dir": Path("cmuniscout/static"), "cache_directory": root})
            server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            base = f"http://127.0.0.1:{server.server_port}"
            def get(path):
                with urlopen(base + path) as response:
                    return json.load(response)
            try:
                meta = get("/api/meta")
                self.assertFalse(meta["metadata"]["save_loaded"])
                self.assertIn("finishing", meta["columns"]["players"])
                self.assertIn("judgement", meta["columns"]["staff"])
                self.assertIn("employer", meta["columns"]["staff"])
                self.assertEqual(get("/api/players")["total"], 0)
                self.assertEqual(get("/api/staff")["total"], 0)
                people = {"1": {"id": 1, "first": "New", "second": "Save", "player": {}, "job": "player"}}
                bundle = {"format": "boss0102-save-bundle", "blocks": {'e:["people"]:0': [1, json.dumps(people)]}}
                payload = gzip.compress(json.dumps(bundle).encode())
                request = Request(base + "/api/open-save", data=payload, headers={"X-Filename": "selected.boss0102"}, method="POST")
                with urlopen(request) as response:
                    self.assertTrue(json.load(response)["ok"])
                self.assertEqual(get("/api/meta")["metadata"]["source_file"], "selected.boss0102")
                player = get("/api/players")["players"][0]
                self.assertEqual(player["name"], "New Save")
                self.assertIn("finishing", player)
                detail = get(f"/api/player/{player['id']}")
                self.assertEqual(detail["training_recommendation"]["levels"]["Fitness"], "Medium")
            finally:
                server.shutdown()
                server.server_close()
                thread.join()

    def test_no_database_creates_empty_session_and_does_not_load_previous_cache(self):
        seen = []
        def inspect(database, host, port, open_browser, cache_directory=None):
            seen.append(database)
            self.assertTrue(database.exists())
            self.assertEqual(cache_directory, Path.cwd())
        with TemporaryDirectory() as directory:
            with patch("cmuniscout.server.Path.cwd", return_value=Path(directory)), patch("cmuniscout.server._serve", side_effect=inspect):
                serve(None, "127.0.0.1", 0)
        self.assertEqual(len(seen), 1)
        self.assertFalse(seen[0].exists())

    def test_app_window_heartbeat_and_close_endpoints(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            database = root / "empty.sqlite"
            create_empty_database(database)
            app_state = {"started": 0.0, "connected": False, "last_seen": 0.0, "closing_since": None, "stopped": False}
            handler = type("AppWindowHandler", (ScoutHandler,), {"database_path": database, "static_dir": Path("cmuniscout/static"), "cache_directory": root, "app_window_state": app_state})
            server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            base = f"http://127.0.0.1:{server.server_port}"
            try:
                with urlopen(base + "/api/meta") as response:
                    self.assertTrue(json.load(response)["app_window"])
                with urlopen(Request(base + "/api/heartbeat", data=b"", method="POST")) as response:
                    self.assertEqual(response.status, 204)
                self.assertTrue(app_state["connected"])
                self.assertIsNone(app_state["closing_since"])
                with urlopen(Request(base + "/api/close", data=b"", method="POST")) as response:
                    self.assertEqual(response.status, 204)
                self.assertIsNotNone(app_state["closing_since"])
                # Reloading cancels pending close when the new page sends a heartbeat.
                with urlopen(Request(base + "/api/heartbeat", data=b"", method="POST")) as response:
                    self.assertEqual(response.status, 204)
                self.assertIsNone(app_state["closing_since"])
            finally:
                server.shutdown()
                server.server_close()
                thread.join()


if __name__ == "__main__":
    unittest.main()
