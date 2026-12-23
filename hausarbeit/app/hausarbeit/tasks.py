"""Aufgaben und Fälligkeit."""

from collections import defaultdict
from datetime import date, datetime, timedelta

from . import clock, fields
from .errors import Rejected

MAX_PLACES = 50


def due_date(rhythm: int | None, last_done: date | None, added: date) -> date | None:
    """Ohne Rhythmus nie fällig, neue Aufgaben sofort, sonst letzte Erledigung plus Rhythmus."""
    if rhythm is None:
        return None
    return last_done + timedelta(days=rhythm) if last_done else added


def list_tasks(con) -> list[dict]:
    today = clock.local_day(clock.now())
    rows = con.execute(
        "SELECT t.*, MAX(e.finished_at) AS last_done"
        " FROM tasks t LEFT JOIN entries e ON e.task = t.id AND e.removed_at IS NULL"
        " GROUP BY t.id"
    ).fetchall()
    rows.sort(key=lambda row: row["title"].casefold())
    places = defaultdict(list)
    for task, name in con.execute("SELECT task, name FROM places"):
        places[task].append(name)
    return [{**_as_dict(row, today), "places": sorted(places[row["id"]], key=str.casefold)} for row in rows]


def list_due(con) -> list[dict]:
    """Was heute dran ist, das am längsten Fällige zuerst."""
    due = [t for t in list_tasks(con) if not t["archived"] and t["due_in"] is not None and t["due_in"] <= 0]
    return sorted(due, key=lambda task: task["due_in"])


def create(con, data: dict) -> int:
    task = _check(data)
    places = _check_places(data)
    task_id = con.execute(
        "INSERT INTO tasks (title, symbol, effort, rhythm, added_at)"
        " VALUES (:title, :symbol, :effort, :rhythm, :added_at)",
        {**task, "added_at": clock.to_text(clock.now())},
    ).lastrowid
    _set_places(con, task_id, dict.fromkeys(places))
    return task_id


def update(con, task_id: int, data: dict):
    find(con, task_id)
    places = _check_places(data)
    con.execute(
        "UPDATE tasks SET title = :title, symbol = :symbol, effort = :effort, rhythm = :rhythm WHERE id = :id",
        {**_check(data), "id": task_id},
    )
    areas = {row["name"]: row["area"] for row in con.execute("SELECT * FROM places WHERE task = ?", (task_id,))}
    _set_places(con, task_id, {name: areas.get(name) for name in places})


def set_archived(con, task_id: int, archived: bool):
    """Archivierte Aufgaben verschwinden aus der Liste, ihr Verlauf und ihre Punkte bleiben."""
    find(con, task_id)
    con.execute(
        "UPDATE tasks SET archived_at = ? WHERE id = ?", (clock.to_text(clock.now()) if archived else None, task_id)
    )


def link_rooms(con, rooms: dict[str, str]):
    """Verbindet Aufgaben mit gleichnamigen Räumen und übernimmt neue Raumnamen aus Home Assistant."""
    by_name = {name.casefold(): area for area, name in rooms.items()}
    old = defaultdict(dict)
    new = defaultdict(dict)
    for task, name, area in con.execute("SELECT task, name, area FROM places").fetchall():
        old[task][name] = area
        area = area if area in rooms else by_name.get(name.casefold())
        # Gibt es den Raum nicht mehr, bleibt sein Name als eigener Bereich stehen.
        name = rooms.get(area, name)
        # Heißen zwei Räume jetzt gleich, bleibt einer davon übrig.
        new[task][name] = area or new[task].get(name)
    for task, places in new.items():
        if places != old[task]:
            _set_places(con, task, places)


def _set_places(con, task_id: int, places: dict[str, str | None]):
    con.execute("DELETE FROM places WHERE task = ?", (task_id,))
    con.executemany(
        "INSERT INTO places (task, name, area) VALUES (?, ?, ?)",
        [(task_id, name, area) for name, area in places.items()],
    )


def find(con, task_id: int):
    row = con.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    if not row:
        raise Rejected("Diese Aufgabe gibt es nicht", 404)
    return row


def _as_dict(row, today: date) -> dict:
    last_done = clock.local_day(datetime.fromisoformat(row["last_done"])) if row["last_done"] else None
    due = due_date(row["rhythm"], last_done, clock.local_day(datetime.fromisoformat(row["added_at"])))
    return {
        **{key: row[key] for key in ("id", "title", "symbol", "effort", "rhythm")},
        "archived": row["archived_at"] is not None,
        "due_in": (due - today).days if due else None,
        "done_days_ago": (today - last_done).days if last_done else None,
    }


def _check(data: dict) -> dict:
    rhythm = data.get("rhythm")
    if rhythm is not None:
        rhythm = fields.whole_number(rhythm, "Rhythmus", 1, fields.MAX_DAYS)
    return {
        "title": fields.text(data, "title", "Name", 80, required=True),
        "symbol": fields.text(data, "symbol", "Symbol", 16),
        "effort": fields.whole_number(data.get("effort"), "Aufwand", 1, fields.MAX_MINUTES),
        "rhythm": rhythm,
    }


def _check_places(data: dict) -> list[str]:
    places = data.get("places", [])
    if not isinstance(places, list) or len(places) > MAX_PLACES:
        raise Rejected(f"Räume: Liste mit höchstens {MAX_PLACES} Einträgen erwartet")
    names = [fields.text({"name": place}, "name", "Raum oder Bereich", 100, required=True) for place in places]
    # Groß- und Kleinschreibung macht keinen neuen Raum.
    return list({name.casefold(): name for name in names}.values())
