"""Ein nachgestelltes Home Assistant: beantwortet die REST-Aufrufe und schickt Ereignisse."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from websockets.sync.server import serve

TOKEN = "geheim"  # noqa: S105


class FakeHomeAssistant:
    def __init__(self):
        self.rooms = [{"id": "a1", "name": "Bad"}]
        self.states = []
        self.sensors = {}
        self.sent = []  # (Handy, Nachricht)
        self.missing = set()  # Handys, die Home Assistant nicht mehr kennt
        self.broken = set()  # Handys, bei denen das Senden scheitert
        self.reason = "Fehler"  # Begründung dazu
        self.down = False
        self.version = "2026.12.3"
        self.resources = []
        self.yaml = False  # Ressourcen stehen in der configuration.yaml
        self.sockets = []
        self.subscribed = threading.Event()
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def answer(self, data, status=200):
                self.send_response(status)
                self.end_headers()
                self.wfile.write(json.dumps(data).encode())

            def do_GET(self):
                if fake.down or self.headers["Authorization"] != f"Bearer {TOKEN}":
                    return self.answer({}, 502)
                if self.path == "/api/states":
                    return self.answer(fake.states)
                if self.path == "/api/config":
                    return self.answer({"version": fake.version})
                self.answer(
                    [
                        {"domain": "light", "services": {"turn_on": {}}},
                        {"domain": "notify", "services": {"notify": {}, "mobile_app_kim": {}, "mobile_app_alex": {}}},
                    ]
                )

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if fake.down or self.headers["Authorization"] != f"Bearer {TOKEN}":
                    return self.answer({}, 502)
                if self.path == "/api/template":
                    return self.answer(fake.rooms if "areas()" in body["template"] else None)
                if self.path.startswith("/api/states/"):
                    fake.sensors[self.path.removeprefix("/api/states/")] = body
                    return self.answer(body)
                phone = self.path.removeprefix("/api/services/notify/")
                if phone in fake.missing:
                    return self.answer({}, 400)
                if phone in fake.broken:
                    return self.answer({"message": fake.reason}, 500)
                fake.sent.append((phone, body))
                self.answer([])

            def log_message(self, *args):
                pass

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.socket = serve(self._talk, "127.0.0.1", 0)
        for server in (self.http, self.socket):
            threading.Thread(target=server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.http.server_port}/api"
        self.socket_url = f"http://127.0.0.1:{self.socket.socket.getsockname()[1]}/api"

    def _talk(self, socket):
        socket.send(json.dumps({"type": "auth_required"}))
        if json.loads(socket.recv())["access_token"] != TOKEN:
            return socket.send(json.dumps({"type": "auth_invalid"}))
        socket.send(json.dumps({"type": "auth_ok"}))
        for raw in socket:
            message = json.loads(raw)
            if message["type"].startswith("lovelace/resources"):
                socket.send(json.dumps({"id": message["id"], "type": "result", **self._resources(message)}))
                continue
            kind = "pong" if message["type"] == "ping" else "result"
            socket.send(json.dumps({"id": message["id"], "type": kind, "success": True}))
            if message.get("event_type") == "area_registry_updated":  # das letzte Abonnement
                self.sockets.append(socket)
                self.subscribed.set()

    def _resources(self, message) -> dict:
        action = message["type"].removeprefix("lovelace/resources").strip("/")
        if action and self.yaml:
            return {"success": False, "error": {"code": "unknown_command", "message": "Unknown command."}}
        if action == "create":
            new = {"id": f"r{len(self.resources)}", "type": message["res_type"], "url": message["url"]}
            self.resources.append(new)
        elif action == "update":
            next(r for r in self.resources if r["id"] == message["resource_id"])["url"] = message["url"]
        elif action == "delete":
            self.resources = [r for r in self.resources if r["id"] != message["resource_id"]]
        return {"success": True, "result": None if action else self.resources}

    def fire(self, event_type: str, data: dict):
        event = {"event_type": event_type, "data": data}
        self.sockets[-1].send(json.dumps({"id": 1, "type": "event", "event": event}))

    def take(self) -> list:
        sent, self.sent = self.sent, []
        return sent

    def close(self):
        self.http.shutdown()
        self.http.server_close()
        self.socket.shutdown()
