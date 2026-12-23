"""Hintergrundarbeit, damit die Oberfläche nie auf Home Assistant wartet."""

import logging
import threading
import time

from . import cards, tasks
from .homeassistant import HomeAssistant
from .reminders import Reminders

log = logging.getLogger(__name__)

TAPPED = "mobile_app_notification_action"
ROOMS_CHANGED = "area_registry_updated"
ROOMS_EVERY = 300  # Sekunden
RECONNECT = 15


class Background:
    def __init__(self, db, ha: HomeAssistant, panel: str = ""):
        self.db = db
        self.ha = ha
        self.app = panel.strip("/")  # Kennung der App in Home Assistant
        self.reminders = Reminders(db, ha, panel)
        self.rooms: dict[str, str] | None = None  # erst nach dem ersten Abgleich bekannt
        self.connected = False
        self._rooms_due = 0.0
        self._wake = threading.Event()
        self._failed = set()

    def start(self):
        for target in (self._work, self._listen):
            threading.Thread(target=target, daemon=True).start()

    def wake(self):
        """Etwas hat sich geändert: nicht erst in einer Minute nachsehen."""
        self._wake.set()

    def _work(self):
        while True:
            self._wake.clear()
            self.work()
            self._wake.wait(60)

    def work(self):
        if time.monotonic() >= self._rooms_due and self._try("Räume lesen", self._refresh_rooms):
            self._rooms_due = time.monotonic() + ROOMS_EVERY
        self._try("Sensor", self._publish_due)
        self._try("Erinnerungen", self.reminders.tick)

    def _publish_due(self):
        """Läuft jede Minute, weil der Sensor bei einem Neustart von Home Assistant verschwindet."""
        with self.db.read() as con:
            due = tasks.list_due(con)
        attributes = {
            "friendly_name": "Fällige Hausarbeit",
            "icon": "mdi:spray-bottle",
            "unit_of_measurement": "Aufgaben",
            "state_class": "measurement",
            "aufgaben": [task["title"] for task in due],
        }
        self.ha.set_sensor("hausarbeit_faellig", len(due), attributes)

    def _refresh_rooms(self):
        rooms = self.ha.rooms()
        with self.db.write() as con:
            tasks.link_rooms(con, rooms)
        self.rooms = rooms

    def _listen(self):
        while True:
            self._try("Verbindung zu Home Assistant", self.listen)
            self.connected = False
            time.sleep(RECONNECT)

    def listen(self):
        for event in self.ha.events(TAPPED, ROOMS_CHANGED):
            if event is None:
                self.connected = True
                self._failed.discard("Verbindung zu Home Assistant")
                log.info("Mit Home Assistant verbunden")
                self._try("Dashboard-Karten", lambda: cards.update(self.ha, self.app))
            elif event["event_type"] == ROOMS_CHANGED:
                self._rooms_due = 0.0
            else:
                action = event["data"].get("action")
                if isinstance(action, str):
                    self._try("Knopf in der Nachricht", lambda action=action: self.reminders.on_action(action))
            self.wake()

    def _try(self, what: str, action) -> bool:
        """Ein Fehler hält die Hintergrundarbeit nie an und steht nur beim ersten Mal im Protokoll."""
        try:
            action()
        except OSError as error:  # Home Assistant ist nicht erreichbar oder lehnt ab
            if what not in self._failed:
                log.warning("%s: %s", what, error)
            self._failed.add(what)
            return False
        except Exception:
            if what not in self._failed:
                log.exception(what)
            self._failed.add(what)
            return False
        self._failed.discard(what)
        return True
