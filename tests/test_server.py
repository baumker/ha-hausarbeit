import base64
import json
import socket
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

from hausarbeit import server
from hausarbeit.background import Background
from hausarbeit.config import Config
from hausarbeit.db import Database
from hausarbeit.homeassistant import HomeAssistant

from .fake_ha import TOKEN, FakeHomeAssistant


class ServerTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        # Der Testaufruf kommt von 127.0.0.1 und spielt hier die Rolle von Home Assistant.
        patch = mock.patch.object(server, "INGRESS_IP", "127.0.0.1")
        patch.start()
        self.addCleanup(patch.stop)
        self.app = server.App(Config(Path(tmp.name), port=0), Database(Path(tmp.name) / "t.db"), "127.0.0.1")
        threading.Thread(target=self.app.serve_forever, daemon=True).start()
        self.addCleanup(self.app.server_close)
        self.addCleanup(self.app.shutdown)

    def get(self, path, headers=None):
        return self.send("GET", path, None, headers)

    def send(self, method, path, body, headers=None):
        url = f"http://127.0.0.1:{self.app.server_port}{path}"
        request = urllib.request.Request(url, body, headers or {}, method=method)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            with opener.open(request, timeout=5) as response:
                return response.status, response.read()
        except urllib.error.HTTPError as error:
            with error:
                return error.code, error.read()

    def state(self, user_id, name):
        # Home Assistant schickt UTF-8-Bytes im Header.
        raw = name.encode().decode("latin-1")
        status, body = self.get("/api/state", {"X-Remote-User-Id": user_id, "X-Remote-User-Display-Name": raw})
        self.assertEqual(status, 200)
        return json.loads(body)["me"]

    def test_signed_in_person_is_recognised(self):
        first = self.state("u1", "Jörg")
        self.assertEqual(first["name"], "Jörg")
        self.assertEqual(self.state("u1", "Jörg")["id"], first["id"])
        other = self.state("u2", "Kim")
        self.assertNotEqual(other["id"], first["id"])
        self.assertNotEqual(other["color"], first["color"])

    def test_simultaneous_first_visits_create_one_person(self):
        ids = []
        threads = [threading.Thread(target=lambda: ids.append(self.state("u1", "Kim")["id"])) for _ in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(ids, [ids[0]] * 8)

    def test_request_without_user_is_rejected(self):
        self.assertEqual(self.get("/api/state")[0], 401)

    def test_other_addresses_are_rejected(self):
        with mock.patch.object(server, "INGRESS_IP", "172.30.32.2"):
            self.assertEqual(self.get("/")[0], 403)
            self.assertEqual(self.get("/api/state", {"X-Remote-User-Id": "u1"})[0], 403)
            self.assertEqual(self.get("/health")[0], 200)

    def test_idle_connections_are_closed(self):
        unfinished = b"POST /api/tasks HTTP/1.0\r\nContent-Type: application/json\r\nContent-Length: 9\r\n\r\n{"
        with mock.patch.object(server.Handler, "timeout", 0.2):
            for sent, answer in ((b"", b""), (unfinished, b" 408 ")):
                with socket.create_connection(("127.0.0.1", self.app.server_port), timeout=5) as connection:
                    connection.sendall(sent)
                    with connection.makefile("rb") as reply:
                        self.assertIn(answer, reply.readline())

    def test_development_mode_stays_on_this_computer(self):
        self.assertEqual(Config(Path("."), dev=True).address, "127.0.0.1")
        self.assertEqual(Config(Path(".")).address, "0.0.0.0")

    def test_web_files_are_served_and_nothing_else(self):
        for path in ("/", "//", "/app.js", "/dialogs.js", "/style.css", "/icon.png"):
            self.assertEqual(self.get(path)[0], 200, path)
        for path in ("/../db.py", "/%2e%2e/db.py", "/gibt-es-nicht"):
            self.assertEqual(self.get(path)[0], 404, path)

    def call(self, method, path, data=None, content_type="application/json"):
        headers = {"X-Remote-User-Id": "u1", "X-Remote-User-Display-Name": "Kim", "Content-Type": content_type}
        status, body = self.send(method, path, json.dumps({} if data is None else data).encode(), headers)
        return status, json.loads(body)

    def test_task_can_be_checked_off_and_undone(self):
        status, task = self.call("POST", "/api/tasks", {"title": "Bad", "effort": 40, "rhythm": 7})
        self.assertEqual(status, 200)
        status, entry = self.call("POST", "/api/entries", {"task": task["id"]})
        self.assertEqual(status, 200)
        self.assertIn("quappe", [item["id"] for item in entry["earned"]])
        own = {item["id"]: item["step"] for item in self.call("GET", "/api/stats")[1]["achievements"]}
        self.assertEqual((own["quappe"], own["haken"]), (1, 0))
        self.assertEqual(self.call("GET", "/api/state")[1]["tasks"][0]["due_in"], 7)
        self.assertEqual(self.call("DELETE", f"/api/entries/{entry['id']}")[0], 200)
        self.assertEqual(self.call("GET", "/api/state")[1]["tasks"][0]["due_in"], 0)
        removed = self.call("GET", "/api/entries?removed=1")[1]["entries"]
        self.assertEqual([item["id"] for item in removed], [entry["id"]])
        self.assertEqual(self.call("POST", f"/api/entries/{entry['id']}/restore")[0], 200)
        self.assertEqual(len(self.call("GET", "/api/entries")[1]["entries"]), 1)

    def test_settings_and_test_message(self):
        choice = {"reminder_time": "19:30", "only_home": False, "phones": {"1": "mobile_app_kim"}}
        self.assertIsNone(self.call("GET", "/api/settings")[1]["available"])
        self.assertEqual(self.call("POST", "/api/persons/1/test")[0], 502)
        fake = FakeHomeAssistant()
        self.addCleanup(fake.close)
        self.app.background = Background(self.app.db, HomeAssistant(fake.url, TOKEN))
        self.assertEqual(self.call("POST", "/api/persons/1/test")[0], 400)
        self.assertEqual(self.call("PUT", "/api/settings", choice)[0], 200)
        saved = self.call("GET", "/api/settings")[1]
        self.assertEqual({name: saved[name] for name in choice}, choice)
        self.assertEqual(saved["available"], ["mobile_app_alex", "mobile_app_kim"])
        self.assertEqual(self.call("POST", "/api/persons/1/test")[0], 200)
        self.assertEqual(fake.take()[0][1]["data"]["actions"][0]["action"], "HAUSARBEIT:test:1")
        fake.down = True
        self.assertEqual(self.call("POST", "/api/persons/1/test")[0], 502)
        self.assertEqual(self.get("/api/settings")[0], 401)

    def test_stats_images_and_export(self):
        png = b"\x89PNG\r\n\x1a\n" + b"\0\0\0\rIHDR" + (4).to_bytes(4) * 2
        user = {"X-Remote-User-Id": "u1"}
        body = {"png": base64.b64encode(png).decode()}
        self.assertEqual(self.call("PUT", "/api/images/3", body)[0], 200)
        self.assertEqual(self.get("/api/images/3", user), (200, png))
        self.assertEqual(self.get("/api/images/4", user)[0], 404)
        self.assertEqual(list(self.call("GET", "/api/stats")[1]["images"]), ["3"])
        self.assertEqual(self.call("DELETE", "/api/images")[0], 200)
        self.assertEqual(self.call("GET", "/api/stats")[1]["images"], {})
        for path in ("/api/stats", "/api/export"):
            self.assertEqual(self.get(path)[0], 401)
        self.assertEqual(self.get("/api/export?vor-import=1", user)[0], 404)
        export = json.loads(self.get("/api/export", user)[1])
        export["padding"] = "x" * 100_000
        self.assertEqual(self.call("POST", "/api/import", export)[0], 200)
        self.assertEqual(self.get("/api/export?vor-import=1", user)[0], 200)
        self.assertEqual(self.call("POST", "/api/import", {})[0], 400)

    def test_starter_set(self):
        packs = self.call("GET", "/api/starter-set")[1]["packs"]
        titles = [task["title"] for task in packs[0]["tasks"]]
        self.assertEqual(self.call("POST", "/api/starter-set", {"titles": titles})[0], 200)
        self.assertEqual(len(self.call("GET", "/api/state")[1]["tasks"]), len(titles))

    def test_changes_need_json(self):
        # So kann keine fremde Webseite über ein einfaches Formular etwas ändern.
        self.assertEqual(self.call("POST", "/api/starter-set", content_type="text/plain")[0], 415)

    def test_bad_requests_get_an_answer(self):
        self.assertEqual(self.call("POST", "/api/tasks", [1])[0], 400)
        self.assertEqual(self.call("POST", "/api/tasks", {"title": "x" * 70000})[0], 413)
        self.assertEqual(self.call("GET", "/api/entries?before=quatsch")[0], 400)
        self.assertEqual(self.call("PUT", "/api/entries/99", {})[0], 404)
        self.assertEqual(self.call("DELETE", "/api/tasks/1")[0], 404)
