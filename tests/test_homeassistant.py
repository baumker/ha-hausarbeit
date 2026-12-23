import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from hausarbeit import tasks
from hausarbeit.config import Config
from hausarbeit.db import Database
from hausarbeit.homeassistant import RoomSync
from hausarbeit.server import App


class FakeHomeAssistant(BaseHTTPRequestHandler):
    answer = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        allowed = self.headers["Authorization"] == "Bearer geheim" and self.path == "/api/template"
        ready = self.answer is not None and "areas()" in body["template"]
        self.send_response(200 if allowed and ready else 502)
        self.end_headers()
        self.wfile.write(json.dumps(self.answer).encode())

    def log_message(self, *args):
        pass


class RoomSyncTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home_assistant = HTTPServer(("127.0.0.1", 0), FakeHomeAssistant)
        threading.Thread(target=home_assistant.serve_forever, daemon=True).start()
        self.addCleanup(home_assistant.server_close)
        self.addCleanup(home_assistant.shutdown)
        url = f"http://127.0.0.1:{home_assistant.server_port}/api"
        config = Config(Path(tmp.name), port=0, ha_url=url, ha_token="geheim")
        self.app = App(config, Database(config.db_path), "127.0.0.1")
        self.addCleanup(self.app.server_close)

    def test_rooms_survive_an_outage(self):
        with self.app.db.write() as con:
            tasks.create(con, {"title": "Putzen", "effort": 5, "category": "bad"})
        sync = RoomSync(self.app)
        FakeHomeAssistant.answer = [{"id": "a1", "name": "Bad"}]
        self.assertTrue(sync.refresh())
        FakeHomeAssistant.answer = None
        with self.assertLogs("hausarbeit.homeassistant", "WARNING"):
            self.assertFalse(sync.refresh())
        self.assertEqual(self.app.rooms, {"a1": "Bad"})
        with self.app.db.read() as con:
            self.assertEqual(tasks.list_tasks(con)[0]["category"], "Bad")

    def test_token_stays_out_of_logs(self):
        self.assertNotIn("geheim", repr(self.app.config))
