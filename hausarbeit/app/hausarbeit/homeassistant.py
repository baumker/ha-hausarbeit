"""Verbindung zu Home Assistant: Räume, Handys, Anwesenheit, Nachrichten und Ereignisse."""

import json
import re
import urllib.request

from websockets.exceptions import WebSocketException
from websockets.sync.client import connect

ROOMS_TEMPLATE = (
    "[{% for id in areas() %}{{ {'id': id, 'name': area_name(id)} | to_json }}"
    "{% if not loop.last %},{% endif %}{% endfor %}]"
)
PHONE = re.compile(r"mobile_app_[a-z0-9_]+")
TIMEOUT = 10
SILENCE = 60  # Sekunden ohne Ereignis, danach wird geprüft, ob die Verbindung noch lebt


class HomeAssistant:
    def __init__(self, url: str, token: str):
        self.url = url.rstrip("/")
        self.token = token

    def rooms(self) -> dict[str, str]:
        """Räume als {Kennung: Name}."""
        rooms = json.loads(self._call("template", {"template": ROOMS_TEMPLATE}))
        return {room["id"]: room["name"] for room in rooms}

    def phones(self) -> list[str]:
        """Dienste der Handys mit Companion-App, etwa mobile_app_pixel_9."""
        services = json.loads(self._call("services"))
        names = {name for entry in services if entry["domain"] == "notify" for name in entry["services"]}
        return sorted(name for name in names if PHONE.fullmatch(name))

    def away(self) -> set[str]:
        """Konten der Personen, die sicher nicht zu Hause sind. Wer nicht geortet wird, fehlt hier."""
        states = json.loads(self._call("states"))
        return {
            state["attributes"].get("user_id")
            for state in states
            if state["entity_id"].startswith("person.") and state["state"] not in ("home", "unknown", "unavailable")
        }

    def notify(self, phone: str, message: str, title: str = "", data: dict | None = None):
        self._call(f"services/notify/{phone}", {"message": message, "title": title, "data": data or {}})

    def set_sensor(self, sensor: str, state, attributes: dict):
        self._call(f"states/sensor.{sensor}", {"state": str(state), "attributes": attributes})

    def events(self, *types: str):
        """Liefert Ereignisse, solange die Verbindung steht. Der erste Wert ist None und heißt: verbunden."""
        try:
            yield from self._events(types)
        except WebSocketException as error:
            raise ConnectionError(str(error)) from error

    def _events(self, types):
        url = re.sub("^http", "ws", self.url.removesuffix("/api")) + "/websocket"
        with connect(url, open_timeout=TIMEOUT, close_timeout=1, proxy=None) as socket:
            self._expect(socket, "auth_required")
            socket.send(json.dumps({"type": "auth", "access_token": self.token}))
            self._expect(socket, "auth_ok")
            for number, event_type in enumerate(types, start=1):
                socket.send(json.dumps({"id": number, "type": "subscribe_events", "event_type": event_type}))
                self._expect(socket, "result")
            yield None
            number = len(types)
            waiting = False
            while True:
                try:
                    message = json.loads(socket.recv(timeout=SILENCE))
                except TimeoutError:
                    if waiting:
                        raise ConnectionError("Home Assistant antwortet nicht mehr") from None
                    waiting = True
                    number += 1
                    socket.send(json.dumps({"id": number, "type": "ping"}))
                    continue
                waiting = False
                if message["type"] == "event":
                    yield message["event"]

    @staticmethod
    def _expect(socket, kind: str):
        # Zwischen zwei Anmeldungen kann schon das erste Ereignis ankommen, darum wird übersprungen.
        for _ in range(100):
            message = json.loads(socket.recv(timeout=TIMEOUT))
            if message["type"] == "auth_invalid" or message.get("success") is False:
                break
            if message["type"] == kind:
                return
        raise ConnectionError(f"Home Assistant hat „{kind}“ nicht bestätigt")

    def _call(self, path: str, data: dict | None = None) -> bytes:
        request = urllib.request.Request(  # noqa: S310
            f"{self.url}/{path}",
            None if data is None else json.dumps(data).encode(),
            {"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:  # noqa: S310
            return response.read()
