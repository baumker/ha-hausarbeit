"""Verbindung zu Home Assistant."""

import json
import logging
import threading
import urllib.request

from . import tasks

log = logging.getLogger(__name__)

ROOMS_TEMPLATE = (
    "[{% for id in areas() %}{{ {'id': id, 'name': area_name(id)} | to_json }}"
    "{% if not loop.last %},{% endif %}{% endfor %}]"
)
REFRESH = 300  # Sekunden bis zum nächsten Abgleich
RETRY = 30  # Sekunden nach einem Fehler, etwa weil Home Assistant noch startet


def fetch_rooms(url: str, token: str) -> dict[str, str]:
    """Räume aus Home Assistant als {Kennung: Name}."""
    request = urllib.request.Request(  # noqa: S310
        f"{url}/template",
        json.dumps({"template": ROOMS_TEMPLATE}).encode(),
        {"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=10) as response:  # noqa: S310
        return {room["id"]: room["name"] for room in json.loads(response.read())}


class RoomSync(threading.Thread):
    """Gleicht die Räume im Hintergrund ab, damit die Oberfläche nie auf Home Assistant wartet."""

    def __init__(self, app):
        super().__init__(daemon=True)
        self.app = app
        self.failed = False

    def run(self):
        pause = threading.Event()
        while True:
            pause.wait(REFRESH if self.refresh() else RETRY)

    def refresh(self) -> bool:
        try:
            rooms = fetch_rooms(self.app.config.ha_url, self.app.config.ha_token)
            with self.app.db.write() as con:
                tasks.link_rooms(con, rooms)
        except Exception as error:
            # Ohne Verbindung gelten die zuletzt bekannten Räume weiter.
            if not self.failed:
                log.warning("Räume konnten nicht gelesen werden: %s", error)
            self.failed = True
            return False
        self.app.rooms = rooms
        self.failed = False
        return True
