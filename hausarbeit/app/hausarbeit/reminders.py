"""Erinnerungen aufs Handy und der „Erledigt“-Knopf darin."""

import logging
from datetime import UTC, datetime
from urllib.error import HTTPError

from . import clock, entries, settings, tasks
from .errors import Rejected
from .homeassistant import HomeAssistant, explain

log = logging.getLogger(__name__)

SINGLE = 3  # so viele Aufgaben bekommen eine eigene Nachricht, der Rest teilt sich eine
REST = 0  # Kennung der Sammelnachricht, Aufgaben beginnen bei 1
ACTION = "HAUSARBEIT"


class Reminders:
    def __init__(self, db, ha: HomeAssistant, panel: str = ""):
        self.db = db
        self.ha = ha
        self.panel = panel  # Seite, die beim Tippen auf die Nachricht aufgeht

    def tick(self):
        """Läuft jede Minute und nach jeder Änderung: aufräumen, dann erinnern."""
        with self.db.read() as con:
            due = tasks.list_due(con)
            options = settings.load(con)
            persons = con.execute(
                "SELECT id, ha_id, phone, reminded_on FROM persons WHERE phone IS NOT NULL"
            ).fetchall()
        self._clear_done({task["id"] for task in due})
        now = clock.now().astimezone()
        today = now.date().isoformat()
        time = options["reminder_time"]
        waiting = [person for person in persons if person["reminded_on"] != today]
        if not time or now.strftime("%H:%M") < time or not waiting:
            return
        away = self.ha.away() if options["only_home"] and due else set()
        problem = None
        for person in waiting:
            if person["ha_id"] in away:
                continue  # wird nachgeholt, sobald die Person heute noch heimkommt
            try:
                self._remind(person, due)
            except HTTPError as error:
                if error.code >= 500:
                    problem = error  # Home Assistant startet vielleicht noch, in einer Minute geht es weiter
                    continue
                log.warning("%s nimmt keine Nachrichten an: %s", person["phone"], error)
            # Erst nach dem Versand gilt der Tag als erledigt.
            with self.db.write() as con:
                con.execute("UPDATE persons SET reminded_on = ? WHERE id = ?", (today, person["id"]))
        if problem:
            raise problem

    def test(self, person_id: int):
        with self.db.read() as con:
            person = con.execute("SELECT id, phone FROM persons WHERE id = ?", (person_id,)).fetchone()
        if not person or not person["phone"]:
            raise Rejected("Bitte zuerst ein Handy auswählen und speichern")
        try:
            self.ha.notify(
                person["phone"],
                "Die Nachricht ist angekommen. Tippe auf den Knopf, um auch ihn zu testen.",
                "Hausarbeit",
                self._data("test", [("test", person["id"], "Knopf testen")]),
            )
        except OSError as error:
            reason = explain(error)
            log.warning("Testnachricht an %s fehlgeschlagen: %s", person["phone"], reason)
            raise Rejected(_advice(error, reason), 502) from None

    def on_action(self, action: str):
        """Jemand hat einen Knopf in einer Nachricht angetippt."""
        match action.split(":"):
            case [prefix, "test", person] if prefix == ACTION and person.isdecimal():
                with self.db.read() as con:
                    row = con.execute("SELECT phone FROM persons WHERE id = ?", (int(person),)).fetchone()
                if row and row["phone"]:
                    self.ha.notify(row["phone"], "Der Knopf funktioniert.", "Hausarbeit", self._data("test"))
            case [prefix, task, person, sent] if prefix == ACTION and all(p.isdecimal() for p in (task, person, sent)):
                self._complete(int(task), int(person), int(sent))

    def _complete(self, task_id: int, person_id: int, sent: int):
        since = clock.to_text(datetime.fromtimestamp(sent, UTC))
        with self.db.write() as con:
            # Tippen zwei Leute auf denselben Knopf, zählt nur der erste.
            done = con.execute(
                "SELECT 1 FROM entries WHERE task = ? AND removed_at IS NULL AND finished_at >= ?", (task_id, since)
            ).fetchone()
            if done:
                return
            try:
                entries.create(con, {"task": task_id, "persons": [person_id]}, person_id)
            except Rejected as error:
                log.warning("„Erledigt“ aus der Nachricht wurde nicht übernommen: %s", error)

    def _remind(self, person, due: list[dict]):
        sent = int(clock.now().timestamp())
        single = due if len(due) <= SINGLE else due[:SINGLE]
        for task in single:
            overdue = -task["due_in"]
            text = (
                "Heute fällig"
                if not overdue
                else "Seit gestern fällig"
                if overdue == 1
                else f"Seit {overdue} Tagen fällig"
            )
            places = ", ".join(task["places"]) if len(task["places"]) < 3 else f"{len(task['places'])} Räume"
            details = [text, f"{task['effort']} Min.", *([places] if places else [])]
            button = (task["id"], f"{person['id']}:{sent}", "Erledigt")
            # Vor dem Senden merken: lieber einmal zu viel aufräumen als eine Nachricht vergessen.
            self._remember(person["id"], task["id"])
            self.ha.notify(
                person["phone"],
                " · ".join(details),
                f"{task['symbol']} {task['title']}".strip(),
                self._data(task["id"], [button]),
            )
        rest = due[len(single) :]
        if rest:
            self._remember(person["id"], REST)
            title = "1 weitere Aufgabe" if len(rest) == 1 else f"{len(rest)} weitere Aufgaben"
            self.ha.notify(person["phone"], ", ".join(task["title"] for task in rest), title, self._data(REST))

    def _remember(self, person_id: int, task_id: int):
        with self.db.write() as con:
            con.execute("INSERT OR IGNORE INTO reminders (person, task) VALUES (?, ?)", (person_id, task_id))

    def _clear_done(self, due: set[int]):
        """Entfernt Nachrichten zu Aufgaben, die inzwischen erledigt sind, von allen Handys."""
        with self.db.read() as con:
            shown = con.execute(
                "SELECT r.person, r.task, p.phone FROM reminders r JOIN persons p ON p.id = r.person"
            ).fetchall()
        for row in shown:
            # Die Sammelnachricht verschwindet, wenn gar nichts mehr fällig ist.
            if row["task"] in due or (row["task"] == REST and due):
                continue
            if row["phone"]:
                try:
                    self.ha.notify(row["phone"], "clear_notification", data={"tag": _tag(row["task"])})
                except HTTPError as error:
                    if error.code >= 500:
                        continue
                    log.info("%s ist nicht mehr da: %s", row["phone"], error)
            with self.db.write() as con:
                con.execute("DELETE FROM reminders WHERE person = ? AND task = ?", (row["person"], row["task"]))

    def _data(self, tag, buttons=()) -> dict:
        data = {"tag": _tag(tag), "group": "hausarbeit", "channel": "Hausarbeit"}
        if self.panel:
            data["clickAction"] = data["url"] = self.panel
        if buttons:
            data["actions"] = [
                {"action": f"{ACTION}:{first}:{second}", "title": title} for first, second, title in buttons
            ]
        return data


def _advice(error: OSError, reason: str) -> str:
    """Was die Person nach einer gescheiterten Testnachricht tun kann."""
    if "local push" in reason:
        return (
            "Das Handy ist gerade nicht mit Home Assistant verbunden. Öffne darauf die Companion-App und erlaube ihr "
            "die dauerhafte Verbindung, dann teste noch einmal."
        )
    if isinstance(error, HTTPError) and error.code == 400:
        return "Home Assistant kennt dieses Handy nicht mehr. Öffne die Einstellungen neu und wähle es noch einmal aus."
    if isinstance(error, TimeoutError):
        return "Home Assistant hat nicht rechtzeitig geantwortet. Die Nachricht kann trotzdem noch ankommen."
    return f"Home Assistant konnte die Nachricht nicht senden ({reason})"


def _tag(task) -> str:
    return f"hausarbeit-{task}"
