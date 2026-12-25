"""Aufgaben und Fälligkeit."""

from collections import defaultdict
from datetime import date, datetime, timedelta

from . import clock, fields
from .errors import Rejected
from .schedule import DAY, Schedule

MAX_PLACES = 50
MAX_EVERY = 12  # Wochen oder Monate zwischen festen Terminen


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


def fixed_due(schedule: Schedule, done: list[date], season: tuple[int, int] | None, today: date) -> date | None:
    """Der erste feste Termin, der noch offen ist. Abhaken gilt für den letzten Termin, wenn er noch offen war.

    Sonst gilt es für den nächsten, wenn er näher liegt als der letzte.
    """
    covered = schedule.until(schedule.start - DAY)
    for day in sorted(done):
        last, following = schedule.until(day), schedule.after(day)
        if last > covered and in_season(season, last):
            covered = last
        elif following - day < day - last:
            covered = max(covered, following)
    due = _next_in_season(schedule, season, covered)
    # Was in der letzten Saison liegen blieb, beginnt mit der nächsten neu.
    while season and due and (end := _first_of_month(due, season[1] % 12 + 1)) <= today:
        due = _next_in_season(schedule, season, end - DAY)
    return due


def _next_in_season(schedule: Schedule, season: tuple[int, int] | None, day: date) -> date | None:
    for _ in range(50):
        due = schedule.after(day)
        if in_season(season, due):
            return due
        day = _first_of_month(due, season[0]) - DAY
    return None  # etwa jährlich im Januar bei einer Saison im Sommer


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
    done = defaultdict(list)
    for task, moment in con.execute(
        "SELECT e.task, e.finished_at FROM entries e JOIN tasks t ON t.id = e.task"
        " WHERE t.fixed_since IS NOT NULL AND e.removed_at IS NULL"
    ):
        done[task].append(clock.local_day(datetime.fromisoformat(moment)))
    return [
        {**_as_dict(row, today, done[row["id"]]), "places": sorted(places[row["id"]], key=str.casefold)} for row in rows
    ]


def list_due(con) -> list[dict]:
    """Was heute dran ist, das am längsten Fällige zuerst."""
    due = [t for t in list_tasks(con) if not t["archived"] and t["due_in"] is not None and t["due_in"] <= 0]
    return sorted(due, key=lambda task: task["due_in"])


def create(con, data: dict, first_due: date | None = None) -> int:
    task = _check(data)
    places = _check_places(data)
    starts = _check_starts(data)
    dates = {"first_due": first_due and first_due.isoformat(), "fixed_since": None, "planned_at": None}
    if _is_fixed(task):
        dates = _first_dates(task, starts)
    elif starts and task["rhythm"]:
        dates = _planned(starts)
    task_id = con.execute(
        "INSERT INTO tasks (title, symbol, effort, rhythm, weekdays, month_day, season_start, season_end,"
        " first_due, fixed_since, planned_at, added_at)"
        " VALUES (:title, :symbol, :effort, :rhythm, :weekdays, :month_day, :season_start, :season_end,"
        " :first_due, :fixed_since, :planned_at, :added_at)",
        {**task, **dates, "added_at": clock.to_text(clock.now())},
    ).lastrowid
    _set_places(con, task_id, dict.fromkeys(places))
    return task_id


def update(con, task_id: int, data: dict):
    old = find(con, task_id)
    task = _check(data)
    places = _check_places(data)
    con.execute(
        "UPDATE tasks SET title = :title, symbol = :symbol, effort = :effort, rhythm = :rhythm,"
        " weekdays = :weekdays, month_day = :month_day, season_start = :season_start, season_end = :season_end,"
        " first_due = :first_due, fixed_since = :fixed_since, planned_at = :planned_at WHERE id = :id",
        {**task, **_changed_dates(old, task, _check_starts(data)), "id": task_id},
    )
    areas = {row["name"]: row["area"] for row in con.execute("SELECT * FROM places WHERE task = ?", (task_id,))}
    _set_places(con, task_id, {name: areas.get(name) for name in places})


def _is_fixed(task) -> bool:
    return bool(task["weekdays"] or task["month_day"])


def _schedule(task, start: date) -> Schedule:
    mask = task["weekdays"] or 0
    return Schedule(task["rhythm"], tuple(day for day in range(7) if mask >> day & 1), task["month_day"], start)


def _first_dates(task, starts: date | None) -> dict:
    """Feste Termine beginnen frühestens heute. starts wählt, welche Woche oder welcher Monat an der Reihe ist."""
    today = clock.local_day(clock.now())
    start = max(starts or today, today)
    first_due = _schedule(task, start).after(start - DAY)
    _check_season(task, first_due)
    return {"first_due": first_due.isoformat(), "fixed_since": today.isoformat(), "planned_at": None}


def _check_season(task, first_due: date):
    season = (task["season_start"], task["season_end"]) if task["season_start"] else None
    if not _next_in_season(_schedule(task, first_due), season, first_due - DAY):
        raise Rejected("In dieser Saison liegt kein Termin")


def _planned(starts: date) -> dict:
    """Bei „alle X Tage“ gilt der gewählte Tag, bis die Aufgabe das nächste Mal abgehakt wird."""
    now = clock.now()
    first_due = max(starts, clock.local_day(now))
    return {"first_due": first_due.isoformat(), "fixed_since": None, "planned_at": clock.to_text(now)}


def _changed_dates(old, task: dict, starts: date | None) -> dict:
    kept = {key: old[key] for key in ("first_due", "fixed_since", "planned_at")}
    if not _is_fixed(task):
        if starts and task["rhythm"]:
            return _planned(starts)
        return dict.fromkeys(kept) if _is_fixed(old) else kept
    same = all(old[key] == task[key] for key in ("rhythm", "weekdays", "month_day"))
    if same and starts is None:
        _check_season(task, date.fromisoformat(old["first_due"]))
        return kept
    dates = _first_dates(task, starts)
    if same:
        # Bleiben die Termine gleich, darf etwa ein neuer Name nichts Überfälliges verschieben.
        before, now = (_schedule(task, date.fromisoformat(day)) for day in (old["first_due"], dates["first_due"]))
        if before.after(now.start - DAY) == now.start:
            return kept
    return dates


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


def _as_dict(row, today: date, done: list[date]) -> dict:
    last_done = clock.local_day(datetime.fromisoformat(row["last_done"])) if row["last_done"] else None
    added = clock.local_day(datetime.fromisoformat(row["added_at"]))
    first_due = date.fromisoformat(row["first_due"]) if row["first_due"] else added
    fixed = _is_fixed(row)
    if row["rhythm"] and not fixed and not row["planned_at"]:
        # Wird der Rhythmus später kürzer, rückt auch der erste Termin nach vorne.
        first_due = min(first_due, added + timedelta(days=row["rhythm"]))
    season = (row["season_start"], row["season_end"]) if row["season_start"] else None
    cycle = row["rhythm"]
    if fixed:
        schedule = _schedule(row, first_due)
        since = date.fromisoformat(row["fixed_since"])
        due = fixed_due(schedule, [day for day in done if day >= since], season, today)
        if due:
            cycle = max(1, (due - (last_done or schedule.until(due - DAY))).days)
    else:
        planned = row["planned_at"] and (not row["last_done"] or row["last_done"] <= row["planned_at"])
        due = due_date(row["rhythm"], None if planned else last_done, first_due)
        if due:
            due = due_in_season(due, season, today)
    return {
        **{key: row[key] for key in ("id", "title", "symbol", "effort", "rhythm", "month_day")},
        "weekdays": list(schedule.weekdays) if fixed else [],
        "starts": first_due.isoformat() if fixed else None,
        "cycle": cycle,  # Tage, über die der Balken leer wird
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
    weekdays, month_day = data.get("weekdays") or None, data.get("month_day")
    if weekdays is not None:
        if not isinstance(weekdays, list):
            raise Rejected("Wochentage: Liste erwartet")
        weekdays = sum({1 << fields.whole_number(day, "Wochentag", 0, 6) for day in weekdays})
    if month_day is not None:
        month_day = fields.whole_number(month_day, "Tag im Monat", 1, 31)
    if weekdays and month_day:
        raise Rejected("Bitte entweder Wochentage oder einen Tag im Monat wählen")
    if weekdays or month_day:
        fields.whole_number(rhythm, "Abstand in Wochen oder Monaten", 1, MAX_EVERY)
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
        "weekdays": weekdays,
        "month_day": month_day,
    }


def _check_starts(data: dict) -> date | None:
    starts = data.get("starts")
    if starts is None:
        return None
    try:
        day = date.fromisoformat(starts)
    except (TypeError, ValueError):
        raise Rejected("Nächster Termin ist ungültig") from None
    if abs((day - clock.local_day(clock.now())).days) > fields.MAX_DAYS:
        raise Rejected("Der nächste Termin liegt zu weit weg")
    return day


def _check_places(data: dict) -> list[str]:
    places = data.get("places", [])
    if not isinstance(places, list) or len(places) > MAX_PLACES:
        raise Rejected(f"Räume: Liste mit höchstens {MAX_PLACES} Einträgen erwartet")
    names = [fields.text({"name": place}, "name", "Raum oder Bereich", 100, required=True) for place in places]
    # Groß- und Kleinschreibung macht keinen neuen Raum.
    return list({name.casefold(): name for name in names}.values())
