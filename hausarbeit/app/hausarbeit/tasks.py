"""Aufgaben und Fälligkeit."""

from collections import defaultdict
from datetime import date, datetime, timedelta

from . import clock, fields
from .errors import Rejected

MAX_PLACES = 50


def due_date(rhythm: int | None, last_done: date | None, first_due: date) -> date | None:
    """Ohne Rhythmus nie fällig, sonst letzte Erledigung plus Rhythmus."""
    if rhythm is None:
        return None
    return last_done + timedelta(days=rhythm) if last_done else first_due


def in_season(season: tuple[int, int] | None, day: date) -> bool:
    """Eine Saison sind zwei Monate, beide eingeschlossen. (12, 3) reicht über den Jahreswechsel."""
    if season is None:
        return True
    start, end = season
    return start <= day.month <= end if start <= end else day.month >= start or day.month <= end


def due_in_season(due: date, season: tuple[int, int] | None, today: date) -> date:
    """Verschiebt einen Termin in die Saison. Was in der letzten liegen blieb, beginnt mit der nächsten neu."""
    while season:
        if not in_season(season, due):
            due = _first_of_month(due, season[0])
        after = _first_of_month(due, season[1] % 12 + 1)
        if after > today:
            break
        due = after
    return due


def _first_of_month(after: date, month: int) -> date:
    return date(after.year + (month <= after.month), month, 1)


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


def create(con, data: dict, first_due: date | None = None) -> int:
    task = _check(data)
    places = _check_places(data)
    task_id = con.execute(
        "INSERT INTO tasks (title, symbol, effort, rhythm, season_start, season_end, first_due, added_at)"
        " VALUES (:title, :symbol, :effort, :rhythm, :season_start, :season_end, :first_due, :added_at)",
        {**task, "first_due": first_due and first_due.isoformat(), "added_at": clock.to_text(clock.now())},
    ).lastrowid
    _set_places(con, task_id, dict.fromkeys(places))
    return task_id


def update(con, task_id: int, data: dict):
    find(con, task_id)
    places = _check_places(data)
    con.execute(
        "UPDATE tasks SET title = :title, symbol = :symbol, effort = :effort, rhythm = :rhythm,"
        " season_start = :season_start, season_end = :season_end WHERE id = :id",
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
    added = clock.local_day(datetime.fromisoformat(row["added_at"]))
    first_due = date.fromisoformat(row["first_due"]) if row["first_due"] else added
    if row["rhythm"]:
        # Wird der Rhythmus später kürzer, rückt auch der erste Termin nach vorne.
        first_due = min(first_due, added + timedelta(days=row["rhythm"]))
    season = (row["season_start"], row["season_end"]) if row["season_start"] else None
    due = due_date(row["rhythm"], last_done, first_due)
    if due:
        due = due_in_season(due, season, today)
    return {
        **{key: row[key] for key in ("id", "title", "symbol", "effort", "rhythm")},
        "season": season,
        "in_season": in_season(season, today),
        "archived": row["archived_at"] is not None,
        "due_in": (due - today).days if due else None,
        "done_days_ago": (today - last_done).days if last_done else None,
    }


def _check(data: dict) -> dict:
    rhythm = data.get("rhythm")
    if rhythm is not None:
        rhythm = fields.whole_number(rhythm, "Rhythmus", 1, fields.MAX_DAYS)
    season = data.get("season")
    if season is not None:
        if not isinstance(season, list) or len(season) != 2:
            raise Rejected("Saison: zwei Monate erwartet")
        season = [fields.whole_number(month, "Saison", 1, 12) for month in season]
        if season[1] % 12 + 1 == season[0]:
            season = None  # zwölf Monate sind keine Saison
    return {
        "season_start": season and season[0],
        "season_end": season and season[1],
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
