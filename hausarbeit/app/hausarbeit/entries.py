"""Abhaken und Verlauf. Gelöschte Einträge bleiben gespeichert und lassen sich zurückholen."""

from . import clock, fields, tasks
from .errors import Rejected

PAGE = 50


def create(con, data: dict, me: int) -> int:
    task = tasks.find(con, fields.whole_number(data.get("task"), "Aufgabe", 1, 2**62))
    if task["archived_at"]:
        raise Rejected("Diese Aufgabe ist archiviert", 409)
    # Punkte zählen den üblichen Aufwand, nicht die eingetragene Dauer.
    entry = {
        "task": task["id"],
        "finished_at": clock.to_text(clock.now()),
        "duration": task["effort"],
        "points": task["effort"],
        "comment": "",
        **_check(data),
    }
    entry_id = con.execute(
        "INSERT INTO entries (task, finished_at, duration, points, comment)"
        " VALUES (:task, :finished_at, :duration, :points, :comment)",
        entry,
    ).lastrowid
    _set_persons(con, entry_id, data.get("persons", [me]))
    return entry_id


def update(con, entry_id: int, data: dict):
    """Ändert nur, was mitgeschickt wird."""
    if _find(con, entry_id)["removed_at"]:
        raise Rejected("Dieser Eintrag ist gelöscht", 409)
    # Die Spaltennamen kommen aus _check, nie aus der Anfrage.
    for column, value in _check(data).items():
        con.execute(f"UPDATE entries SET {column} = ? WHERE id = ?", (value, entry_id))
    if "persons" in data:
        con.execute("DELETE FROM helpers WHERE entry = ?", (entry_id,))
        _set_persons(con, entry_id, data["persons"])


def set_removed(con, entry_id: int, removed: bool):
    _find(con, entry_id)
    con.execute(
        "UPDATE entries SET removed_at = ? WHERE id = ?", (clock.to_text(clock.now()) if removed else None, entry_id)
    )


def history(con, removed: bool = False, before: tuple[str, int] | None = None) -> dict:
    """Neueste zuerst. before ist der letzte Eintrag der vorigen Seite."""
    where = "e.removed_at IS NOT NULL" if removed else "e.removed_at IS NULL"
    if before:
        where += " AND (e.finished_at, e.id) < (?, ?)"
    rows = con.execute(
        "SELECT e.id, e.finished_at, e.duration, e.points, e.comment, t.title, t.symbol"
        f" FROM entries e JOIN tasks t ON t.id = e.task WHERE {where}"
        " ORDER BY e.finished_at DESC, e.id DESC LIMIT ?",
        (*(before or ()), PAGE + 1),
    ).fetchall()
    page = [dict(row) for row in rows[:PAGE]]
    for entry in page:
        helpers = con.execute("SELECT person FROM helpers WHERE entry = ? ORDER BY person", (entry["id"],))
        entry["persons"] = [row["person"] for row in helpers]
    return {"entries": page, "more": len(rows) > PAGE}


def _check(data: dict) -> dict:
    checked = {}
    if "finished_at" in data:
        checked["finished_at"] = fields.past_moment(data["finished_at"])
    if "duration" in data:
        checked["duration"] = fields.whole_number(data["duration"], "Dauer", 1, fields.MAX_MINUTES)
    if "comment" in data:
        checked["comment"] = fields.text(data, "comment", "Notiz", 500)
    return checked


def _set_persons(con, entry_id: int, persons):
    if not isinstance(persons, list) or not persons:
        raise Rejected("Wer hat es gemacht? Bitte jemanden auswählen")
    known = {row["id"] for row in con.execute("SELECT id FROM persons")}
    if not all(type(person) is int and person in known for person in persons):
        raise Rejected("Diese Person gibt es nicht")
    con.executemany(
        "INSERT INTO helpers (entry, person) VALUES (?, ?)", [(entry_id, person) for person in set(persons)]
    )


def _find(con, entry_id: int):
    row = con.execute("SELECT removed_at FROM entries WHERE id = ?", (entry_id,)).fetchone()
    if not row:
        raise Rejected("Diesen Eintrag gibt es nicht", 404)
    return row
