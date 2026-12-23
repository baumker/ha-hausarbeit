import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock
from urllib.parse import unquote

from hausarbeit import cards, server, tasks
from hausarbeit.background import Background
from hausarbeit.config import Config
from hausarbeit.db import Database
from hausarbeit.homeassistant import HomeAssistant
from hausarbeit.persons import ensure_person, list_persons

from .fake_ha import TOKEN, FakeHomeAssistant


class CardsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.fake = FakeHomeAssistant()
        self.addCleanup(self.fake.close)
        self.db = Database(Path(tmp.name) / "t.db")
        # REST und WebSocket liegen im nachgestellten Home Assistant auf zwei Ports.
        rest, self.ha = HomeAssistant(self.fake.url, TOKEN), HomeAssistant(self.fake.socket_url, TOKEN)
        self.ha.version, self.ha.phones = rest.version, rest.phones
        patch = mock.patch.object(server, "INGRESS_IP", "127.0.0.1")
        patch.start()
        self.addCleanup(patch.stop)
        background = Background(self.db, self.ha, "/ab12_hausarbeit")
        self.app = server.App(Config(Path(tmp.name), port=0), self.db, "127.0.0.1", background)
        threading.Thread(target=self.app.serve_forever, daemon=True).start()
        self.addCleanup(self.app.server_close)
        self.addCleanup(self.app.shutdown)

    def call(self, method, path, body=None, user="kim"):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.app.server_port}/api/{path}",
            None if method == "GET" else json.dumps(body or {}).encode(),
            {"Content-Type": "application/json", "X-Remote-User-Id": user, "X-Remote-User-Name": user},
            method=method,
        )
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            with opener.open(request, timeout=5) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.loads(error.read())

    def test_install_and_remove(self):
        other = {"id": "x", "type": "module", "url": "/local/andere-karte.js"}
        self.fake.resources.append(other)
        self.assertIs(self.call("GET", "settings")[1]["cards"], False)
        for _ in range(2):  # Ein zweites Mal legt nichts doppelt an.
            self.assertEqual(self.call("POST", "cards")[0], 200)
        self.assertEqual(len(self.fake.resources), 2)
        self.assertIn('const app = "ab12_hausarbeit";', unquote(self.fake.resources[1]["url"]))
        self.assertIs(self.call("GET", "settings")[1]["cards"], True)
        self.assertEqual(self.call("DELETE", "cards")[0], 200)
        self.assertEqual(self.fake.resources, [other])
        self.assertEqual(self.call("PUT", "cards")[0], 404)

    def test_new_version_updates_only_an_existing_entry(self):
        cards.update(self.ha, "ab12_hausarbeit")
        self.assertEqual(self.fake.resources, [])
        cards.install(self.ha, "alt_hausarbeit")
        cards.update(self.ha, "ab12_hausarbeit")
        self.assertEqual([r["url"] for r in self.fake.resources], [cards.resource_url("ab12_hausarbeit")])

    def test_reasons_why_installing_fails(self):
        self.fake.version = "2026.10.4"
        self.assertIn("2026.11", self.call("POST", "cards")[1]["error"])
        self.fake.version = "2027.1.0b2"
        self.fake.yaml = True
        self.assertIn("YAML", self.call("POST", "cards")[1]["error"])
        self.fake.down = True
        with self.assertLogs("hausarbeit.server"):
            self.assertEqual(self.call("POST", "cards")[0], 502)

    def test_looking_at_a_card_does_not_join(self):
        kim = ensure_person(self.db, "kim", "Kim")["id"]
        with self.db.write() as con:
            task = tasks.create(con, {"title": "Bad", "effort": 40, "rhythm": 7})
        self.assertIsNone(self.call("GET", "state?card=1", user="tablet")[1]["me"])
        self.assertIsNone(self.call("GET", "stats?card=1", user="tablet")[1]["me"])
        self.assertEqual(self.call("GET", "state?card=1")[1]["me"]["id"], kim)
        self.assertEqual(self.call("GET", "stats?card=1")[1]["me"], kim)
        # Ohne eigene Person muss die Karte mitschicken, wer es war.
        self.assertEqual(self.call("POST", "entries?card=1", {"task": task}, "tablet")[0], 400)
        self.assertEqual(self.call("POST", "entries?card=1", {"task": task, "persons": [kim]}, "tablet")[0], 200)
        with self.db.read() as con:
            self.assertEqual([person["id"] for person in list_persons(con)], [kim])
