"""SQLite-Datenbank mit nummerierten Schema-Updates."""

import logging
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

log = logging.getLogger(__name__)

# Jedes Update läuft genau einmal. Veröffentlichte Updates nie ändern, nur neue anhängen.
MIGRATIONS = [
    """
    CREATE TABLE persons (
      id INTEGER PRIMARY KEY,
      ha_id TEXT NOT NULL UNIQUE,
      name TEXT NOT NULL,
      color INTEGER NOT NULL,
      joined_at TEXT NOT NULL
    );
    -- effort sind die üblichen Minuten. rhythm sind Tage, NULL heißt „bei Bedarf“.
    CREATE TABLE tasks (
      id INTEGER PRIMARY KEY,
      title TEXT NOT NULL,
      symbol TEXT NOT NULL,
      category TEXT NOT NULL,
      effort INTEGER NOT NULL CHECK (effort > 0),
      rhythm INTEGER CHECK (rhythm > 0),
      added_at TEXT NOT NULL,
      archived_at TEXT
    );
    -- points hält den Aufwand beim Abhaken fest, damit alte Punkte gleich bleiben,
    -- wenn jemand später die Aufgabe ändert.
    CREATE TABLE entries (
      id INTEGER PRIMARY KEY,
      task INTEGER NOT NULL REFERENCES tasks,
      finished_at TEXT NOT NULL,
      duration INTEGER NOT NULL CHECK (duration > 0),
      points INTEGER NOT NULL CHECK (points > 0),
      comment TEXT NOT NULL,
      removed_at TEXT
    );
    CREATE INDEX entries_by_task ON entries (task, finished_at);
    CREATE INDEX entries_by_time ON entries (finished_at, id);
    -- Wer mitgemacht hat, eine Zeile je Person.
    CREATE TABLE helpers (
      entry INTEGER REFERENCES entries,
      person INTEGER REFERENCES persons,
      PRIMARY KEY (entry, person)
    ) WITHOUT ROWID;
    """,
    # Kennung des Raums in Home Assistant. category ist dann sein Name, sonst ein eigener Bereich.
    "ALTER TABLE tasks ADD COLUMN area TEXT;",
    """
    ALTER TABLE persons ADD COLUMN phone TEXT;
    ALTER TABLE persons ADD COLUMN reminded_on TEXT;
    CREATE TABLE settings (name TEXT PRIMARY KEY, value TEXT NOT NULL) WITHOUT ROWID;
    -- Nachrichten, die gerade auf einem Handy stehen können. task 0 ist die Sammelnachricht.
    CREATE TABLE reminders (
      person INTEGER NOT NULL REFERENCES persons,
      task INTEGER NOT NULL,
      PRIMARY KEY (person, task)
    ) WITHOUT ROWID;
    """,
    "CREATE TABLE images (slot INTEGER PRIMARY KEY, png BLOB NOT NULL, added_at TEXT NOT NULL);",
    # Eine Aufgabe kann in mehreren Räumen oder eigenen Bereichen anfallen. area ist die Kennung in Home Assistant.
    """
    CREATE TABLE places (
      task INTEGER NOT NULL REFERENCES tasks,
      name TEXT NOT NULL,
      area TEXT,
      PRIMARY KEY (task, name)
    ) WITHOUT ROWID;
    INSERT INTO places (task, name, area) SELECT id, category, area FROM tasks WHERE category <> '';
    ALTER TABLE tasks DROP COLUMN category;
    ALTER TABLE tasks DROP COLUMN area;
    """,
    # Saison als erster und letzter Monat, leer heißt ganzjährig. first_due ist der erste Termin aus dem Startset.
    """
    ALTER TABLE tasks ADD COLUMN season_start INTEGER CHECK (season_start BETWEEN 1 AND 12);
    ALTER TABLE tasks ADD COLUMN season_end INTEGER CHECK (season_end BETWEEN 1 AND 12);
    ALTER TABLE tasks ADD COLUMN first_due TEXT;
    """,
    # Feste Termine: weekdays hat je Wochentag ein Bit, Montag ist 1. Dann zählt rhythm Wochen, mit month_day Monate.
    # first_due ist bei ihnen der erste Termin, fixed_since der Tag, an dem sie eingestellt wurden.
    """
    ALTER TABLE tasks ADD COLUMN weekdays INTEGER CHECK (weekdays BETWEEN 1 AND 127);
    ALTER TABLE tasks ADD COLUMN month_day INTEGER CHECK (month_day BETWEEN 1 AND 31);
    ALTER TABLE tasks ADD COLUMN fixed_since TEXT;
    """,
    # Zeitpunkt, zu dem jemand first_due bei „alle X Tage“ selbst gewählt hat. Erst ein späteres Abhaken löst ihn ab.
    "ALTER TABLE tasks ADD COLUMN planned_at TEXT;",
]


class Database:
    def __init__(self, path: Path, migrations=None):
        self.path = Path(path)
        self.migrations = MIGRATIONS if migrations is None else migrations
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._migrate()

    def _open(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys = ON")
        return con

    @contextmanager
    def read(self):
        with closing(self._open()) as con:
            yield con

    @contextmanager
    def write(self):
        """Alles im Block wird zusammen gespeichert oder gar nicht."""
        with closing(self._open()) as con:
            con.execute("BEGIN IMMEDIATE")
            try:
                yield con
            except BaseException:
                con.execute("ROLLBACK")
                raise
            con.execute("COMMIT")

    def _migrate(self):
        with closing(self._open()) as con:
            version = con.execute("PRAGMA user_version").fetchone()[0]
            target = len(self.migrations)
            if version > target:
                raise RuntimeError(
                    f"Die Datenbank hat Version {version}, diese App kennt nur {target}. Bitte die App aktualisieren."
                )
            if version == target:
                return
            if version > 0:
                self._backup(con, version)
            for number, script in enumerate(self.migrations[version:], start=version + 1):
                try:
                    con.executescript(f"BEGIN IMMEDIATE;\n{script}\n;PRAGMA user_version = {number};\nCOMMIT;")
                except sqlite3.Error:
                    if con.in_transaction:
                        con.execute("ROLLBACK")
                    raise
                log.info("Datenbank auf Version %s gebracht", number)

    def _backup(self, con, version):
        target = self.path.with_name(f"{self.path.stem}.v{version}.bak")
        with closing(sqlite3.connect(target)) as copy:
            con.backup(copy)
        log.info("Sicherung vor dem Update: %s", target)
