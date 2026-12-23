"""Aufgaben und Fälligkeit."""

from datetime import date, datetime, timedelta

from . import clock, fields
from .errors import Rejected

# Titel, Symbol, Kategorie, Minuten, Rhythmus in Tagen (None = bei Bedarf)
STARTER_SET = [
    ("Abwaschen", "🍽️", "Küche", 15, 1),
    ("Küche wischen", "🧽", "Küche", 15, 7),
    ("Kühlschrank auswischen", "🧊", "Küche", 20, 30),
    ("Bad putzen", "🛁", "Bad", 40, 7),
    ("Handtücher wechseln", "🧼", "Bad", 5, 7),
    ("Staubsaugen", "🧹", "Wohnung", 25, 7),
    ("Staub wischen", "🪶", "Wohnung", 20, 14),
    ("Fenster putzen", "🪟", "Wohnung", 60, 90),
    ("Wäsche waschen", "🧺", "Wäsche", 20, 4),
    ("Betten beziehen", "🛏️", "Wäsche", 20, 14),
    ("Müll rausbringen", "🗑️", "Sonstiges", 5, 3),
    ("Einkaufen", "🛒", "Sonstiges", 45, None),
]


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
    return [_as_dict(row, today) for row in rows]


def create(con, data: dict) -> int:
    return con.execute(
        "INSERT INTO tasks (title, symbol, category, effort, rhythm, added_at)"
        " VALUES (:title, :symbol, :category, :effort, :rhythm, :added_at)",
        {**_check(data), "added_at": clock.to_text(clock.now())},
    ).lastrowid


def update(con, task_id: int, data: dict):
    find(con, task_id)
    con.execute(
        "UPDATE tasks SET title = :title, symbol = :symbol, category = :category, effort = :effort, rhythm = :rhythm"
        " WHERE id = :id",
        {**_check(data), "id": task_id},
    )


def set_archived(con, task_id: int, archived: bool):
    """Archivierte Aufgaben verschwinden aus der Liste, ihr Verlauf und ihre Punkte bleiben."""
    find(con, task_id)
    con.execute(
        "UPDATE tasks SET archived_at = ? WHERE id = ?", (clock.to_text(clock.now()) if archived else None, task_id)
    )


def add_starter_set(con):
    if con.execute("SELECT 1 FROM tasks LIMIT 1").fetchone():
        raise Rejected("Es gibt schon Aufgaben", 409)
    for values in STARTER_SET:
        create(con, dict(zip(("title", "symbol", "category", "effort", "rhythm"), values, strict=True)))


def find(con, task_id: int):
    row = con.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    if not row:
        raise Rejected("Diese Aufgabe gibt es nicht", 404)
    return row


def _as_dict(row, today: date) -> dict:
    last_done = clock.local_day(datetime.fromisoformat(row["last_done"])) if row["last_done"] else None
    due = due_date(row["rhythm"], last_done, clock.local_day(datetime.fromisoformat(row["added_at"])))
    return {
        **{key: row[key] for key in ("id", "title", "symbol", "category", "effort", "rhythm")},
        "archived": row["archived_at"] is not None,
        "due_in": (due - today).days if due else None,
        "done_days_ago": (today - last_done).days if last_done else None,
    }


def _check(data: dict) -> dict:
    rhythm = data.get("rhythm")
    if rhythm is not None:
        rhythm = fields.whole_number(rhythm, "Rhythmus", 1, 3650)
    return {
        "title": fields.text(data, "title", "Name", 80, required=True),
        "symbol": fields.text(data, "symbol", "Symbol", 16),
        "category": fields.text(data, "category", "Kategorie", 40),
        "effort": fields.whole_number(data.get("effort"), "Aufwand", 1, fields.MAX_MINUTES),
        "rhythm": rhythm,
    }
