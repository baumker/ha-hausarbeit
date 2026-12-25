"""Export und Import aller Daten als eine JSON-Datei."""

import base64
import binascii
import json
import sqlite3
import tempfile
from datetime import date, datetime
from pathlib import Path

from . import clock, entries, fields, images, settings, stats, tasks
from .db import MIGRATIONS, Database
from .errors import Rejected
from .homeassistant import PHONE

# In dieser Reihenfolge, weil spätere Tabellen auf frühere verweisen. Offene Nachrichten gehören nicht dazu.
TABLES = ("persons", "tasks", "places", "entries", "helpers", "settings", "images")
MAX_BODY = 15 * 1024 * 1024  # Home Assistant reicht höchstens 16 MB durch
SAFETY_COPY = "vor-import.json"


def export(con) -> dict:
    version = con.execute("PRAGMA user_version").fetchone()[0]
    tables = {}
    for table in TABLES:
        rows = [dict(row) for row in con.execute(f"SELECT * FROM {table}")]
        tables[table] = [{key: _to_json(value) for key, value in row.items()} for row in rows]
    return {"app": "hausarbeit", "version": version, "exported_at": clock.to_text(clock.now()), "tables": tables}


def replace(con, data: dict, folder: Path):
    """Ersetzt alle Daten. Der bisherige Stand bleibt als Export im Datenordner."""
    tables = _read(data)
    part = folder / f"{SAFETY_COPY}.part"
    part.write_text(json.dumps(export(con), ensure_ascii=False), encoding="utf-8")
    part.replace(folder / SAFETY_COPY)
    con.execute("DELETE FROM reminders")
    for table in reversed(TABLES):
        con.execute(f"DELETE FROM {table}")
    for table in TABLES:
        _insert(con, table, tables[table])
    # Der Import soll nicht sofort Erinnerungen auslösen.
    con.execute("UPDATE persons SET reminded_on = ?", (clock.local_day(clock.now()).isoformat(),))


def _read(data: dict) -> dict[str, list[dict]]:
    """Lädt die Datei in eine Datenbank zur Probe. Erst wenn dort alles stimmt, wird etwas ersetzt."""
    version, tables = data.get("version"), data.get("tables")
    if data.get("app") != "hausarbeit" or type(version) is not int or version < 1 or not isinstance(tables, dict):
        raise Rejected("Das ist kein Export dieser App")
    if version > len(MIGRATIONS):
        raise Rejected("Der Export stammt aus einer neueren Version. Bitte zuerst die App aktualisieren")
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "probe.db"
        old = Database(path, MIGRATIONS[:version])
        try:
            with old.write() as con:
                known = {row["name"] for row in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
                for table in TABLES:
                    if table in known:
                        _insert(con, table, tables.get(table, []))
            # Ältere Exporte durchlaufen dieselben Updates wie die Datenbank.
            with Database(path).read() as con:
                _check(con)
                return {table: [dict(row) for row in con.execute(f"SELECT * FROM {table}")] for table in TABLES}
        except (sqlite3.Error, ValueError, TypeError, KeyError, AttributeError, OverflowError):
            raise Rejected("Der Export ist beschädigt. Es wurde nichts geändert") from None


def _insert(con, table: str, rows: list[dict]):
    types = {row["name"]: row["type"] for row in con.execute(f"PRAGMA table_info({table})")}
    for row in rows:
        # Die Spaltennamen kommen immer aus der Datenbank, nie aus der Datei.
        if not set(row) <= set(types):
            raise ValueError(f"Unbekannte Spalte in {table}")
        values = [_from_json(row.get(name), kind) for name, kind in types.items()]
        con.execute(f"INSERT INTO {table} VALUES ({', '.join('?' * len(values))})", values)


def _check(con):
    """Was die App nicht lesen könnte, darf nicht in die Datenbank."""
    for table, column in (
        ("persons", "joined_at"),
        ("tasks", "added_at"),
        ("tasks", "archived_at"),
        ("tasks", "planned_at"),
        ("entries", "finished_at"),
        ("entries", "removed_at"),
    ):
        for (value,) in con.execute(f"SELECT {column} FROM {table} WHERE {column} IS NOT NULL"):
            if clock.to_text(datetime.fromisoformat(value)) != value:
                raise ValueError("Zeitpunkt ist nicht in UTC")
    for table, column, limit in (
        ("tasks", "effort", fields.MAX_MINUTES),
        ("tasks", "rhythm", fields.MAX_DAYS),
        ("entries", "duration", fields.MAX_MINUTES),
        ("entries", "points", fields.MAX_MINUTES),
    ):
        if con.execute(f"SELECT 1 FROM {table} WHERE {column} > ?", (limit,)).fetchone():
            raise ValueError("Zahl ist zu groß")
    if con.execute("SELECT 1 FROM tasks WHERE (season_start IS NULL) <> (season_end IS NULL)").fetchone():
        raise ValueError("Saison ist unvollständig")
    for column in ("first_due", "fixed_since"):
        for (day,) in con.execute(f"SELECT {column} FROM tasks WHERE {column} IS NOT NULL"):
            date.fromisoformat(day)
    if con.execute("SELECT 1 FROM tasks WHERE planned_at IS NOT NULL AND first_due IS NULL").fetchone():
        raise ValueError("Geplanter Termin fehlt")
    fixed = "(weekdays IS NOT NULL OR month_day IS NOT NULL)"
    if con.execute(
        f"SELECT 1 FROM tasks WHERE {fixed} <> (fixed_since IS NOT NULL)"
        " OR (weekdays IS NOT NULL AND month_day IS NOT NULL)"
        f" OR ({fixed} AND (first_due IS NULL OR rhythm IS NULL OR rhythm > ?))",
        (tasks.MAX_EVERY,),
    ).fetchone():
        raise ValueError("Feste Termine sind unvollständig")
    for (phone,) in con.execute("SELECT phone FROM persons WHERE phone IS NOT NULL"):
        if not PHONE.fullmatch(phone):
            raise ValueError("Handy ist ungültig")
    for row in con.execute("SELECT slot, png FROM images"):
        if not 1 <= row["slot"] <= images.CUP:
            raise ValueError("Bild hat keinen Platz")
        images.check(row["png"])
    saved = settings.load(con)
    if not settings.TIME.fullmatch(saved["reminder_time"]):
        raise ValueError("Uhrzeit ist ungültig")
    tasks.list_tasks(con)
    entries.history(con)
    stats.overview(con)


def _to_json(value):
    return base64.b64encode(value).decode() if isinstance(value, bytes) else value


def _from_json(value, kind: str):
    if value is None:
        return None
    if kind == "BLOB" and isinstance(value, (str, bytes)):
        if isinstance(value, bytes):
            return value
        try:
            return base64.b64decode(value, validate=True)
        except binascii.Error as error:
            raise ValueError("Bild ist beschädigt") from error
    # bool ist in Python auch eine Zahl.
    if type(value) is not {"INTEGER": int, "TEXT": str}[kind]:
        raise TypeError("Falsche Art von Wert")
    return value
