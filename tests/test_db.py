import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from hausarbeit import entries, tasks
from hausarbeit.db import MIGRATIONS, Database

NOW = "2026-01-01T12:00:00+00:00"


class DatabaseTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "sub" / "test.db"

    def version(self):
        with closing(sqlite3.connect(self.path)) as con:
            return con.execute("PRAGMA user_version").fetchone()[0]

    def test_new_database_gets_latest_version(self):
        Database(self.path)
        self.assertEqual(self.version(), len(MIGRATIONS))
        self.assertEqual(list(self.path.parent.glob("*.bak")), [])

    def test_reopening_keeps_data(self):
        with Database(self.path).write() as con:
            con.execute("INSERT INTO persons (id, ha_id, name, color, joined_at) VALUES (1, 'u1', 'Kim', 1, ?)", (NOW,))
        with Database(self.path).read() as con:
            self.assertEqual(con.execute("SELECT name FROM persons").fetchone()[0], "Kim")

    def test_update_makes_backup_first(self):
        with Database(self.path).write() as con:
            con.execute("INSERT INTO persons (id, ha_id, name, color, joined_at) VALUES (1, 'u1', 'Kim', 1, ?)", (NOW,))
        old = len(MIGRATIONS)
        Database(self.path, [*MIGRATIONS, "DELETE FROM persons;"])
        self.assertEqual(self.version(), old + 1)
        with closing(sqlite3.connect(self.path.with_name(f"test.v{old}.bak"))) as con:
            self.assertEqual(con.execute("SELECT name FROM persons").fetchone()[0], "Kim")

    def test_tasks_from_before_fixed_dates_stay_the_same(self):
        with Database(self.path, MIGRATIONS[:6]).write() as con:
            con.execute(
                "INSERT INTO tasks (title, symbol, effort, rhythm, first_due, added_at)"
                " VALUES ('Bad', '', 40, 14, '2026-01-05', ?)",
                (NOW,),
            )
            con.execute(
                "INSERT INTO entries (task, finished_at, duration, points, comment) VALUES (1, ?, 40, 40, '')", (NOW,)
            )
        with Database(self.path).read() as con:
            task = tasks.list_tasks(con)[0]
            self.assertEqual((task["rhythm"], task["cycle"], task["weekdays"], task["starts"]), (14, 14, [], None))
            self.assertEqual(task["due_in"] + task["done_days_ago"], 14)

    def test_tasks_from_0_9_stay_the_same(self):
        fixed = ("2026-01-05", "2026-01-02")
        old = [
            ("Wochen", 2, 5, None, None, None, *fixed),
            ("Monat", 1, None, 31, None, None, *fixed),
            ("Quartal", 3, None, 1, None, None, *fixed),
            ("Jahr", 12, None, 15, None, None, *fixed),
            ("Tage", 30, None, None, 4, 10, "2026-01-20", None),
            ("Neu", 7, None, None, None, None, None, None),
            ("Bedarf", None, None, None, 12, 3, None, None),
        ]
        with Database(self.path, MIGRATIONS[:7]).write() as con:
            con.executemany(
                "INSERT INTO tasks (title, symbol, effort, rhythm, weekdays, month_day, season_start, season_end,"
                f" first_due, fixed_since, added_at) VALUES (?, '', 5, ?, ?, ?, ?, ?, ?, ?, '{NOW}')",
                old,
            )
            con.execute(
                "INSERT INTO entries (task, finished_at, duration, points, comment) VALUES (5, ?, 5, 5, '')", (NOW,)
            )
            before = [dict(row) for row in con.execute("SELECT * FROM tasks")]
        with Database(self.path).write() as con:
            self.assertEqual(
                [dict(row) for row in con.execute("SELECT * FROM tasks")],
                [{**row, "planned_at": None} for row in before],
            )
            self.assertEqual(con.execute("SELECT COUNT(*) FROM entries").fetchone()[0], 1)
            shown = tasks.list_tasks(con)
            # Ein neuer Name darf keinen Termin verschieben, auch wenn der Turnus nicht mehr zur Auswahl steht.
            for task in shown:
                keys = ("title", "effort", "rhythm", "weekdays", "month_day", "season")
                data = {key: task[key] for key in keys}
                tasks.update(con, task["id"], {**data, "season": data["season"] and list(data["season"])})
            self.assertEqual(tasks.list_tasks(con), shown)

    def test_failed_update_changes_nothing(self):
        Database(self.path)
        old = self.version()
        with self.assertRaises(sqlite3.Error):
            Database(self.path, [*MIGRATIONS, "CREATE TABLE halb (id); INSERT INTO gibt_es_nicht VALUES (1);"])
        self.assertEqual(self.version(), old)
        with Database(self.path).read() as con:
            self.assertIsNone(con.execute("SELECT 1 FROM sqlite_master WHERE name = 'halb'").fetchone())

    def test_newer_database_is_refused(self):
        Database(self.path, [*MIGRATIONS, "SELECT 1;"])
        with self.assertRaisesRegex(RuntimeError, "aktualisieren"):
            Database(self.path)

    def test_entry_and_helpers_are_saved_together(self):
        db = Database(self.path)
        with db.write() as con:
            con.execute("INSERT INTO persons (id, ha_id, name, color, joined_at) VALUES (1, 'u1', 'Kim', 1, ?)", (NOW,))
            task = tasks.create(con, {"title": "Bad", "effort": 5})
        with self.assertRaises(sqlite3.IntegrityError), db.write() as con:
            entry = entries.create(con, {"task": task}, me=1)
            con.execute("INSERT INTO helpers VALUES (?, 99)", (entry,))  # Person gibt es nicht
        with db.read() as con:
            self.assertEqual(entries.history(con)["entries"], [])
