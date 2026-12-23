import os
import tempfile
import time
import unittest
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from unittest import mock

from hausarbeit import clock, entries, tasks
from hausarbeit.db import Database
from hausarbeit.errors import Rejected

NOON = datetime(2026, 3, 10, 12, tzinfo=UTC)


class DueDateTest(unittest.TestCase):
    def test_due_date(self):
        added = date(2026, 3, 1)
        self.assertIsNone(tasks.due_date(None, date(2026, 3, 5), added))
        self.assertEqual(tasks.due_date(7, None, added), added)
        self.assertEqual(tasks.due_date(7, date(2026, 2, 26), added), date(2026, 3, 5))


class TaskTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Database(Path(tmp.name) / "t.db")
        self.now = NOON
        patches = [
            mock.patch.object(clock, "now", lambda: self.now),
            mock.patch.dict(os.environ, {"TZ": "Europe/Berlin"}),
        ]
        for patch in patches:
            patch.start()
        self.addCleanup(time.tzset)  # läuft nach dem Zurücksetzen von TZ
        for patch in patches:
            self.addCleanup(patch.stop)
        time.tzset()
        with self.db.write() as con:
            con.executemany(
                "INSERT INTO persons (id, ha_id, name, color, joined_at) VALUES (?, ?, ?, 1, ?)",
                [(1, "u1", "Kim", "x"), (2, "u2", "Alex", "x")],
            )
            self.bath = tasks.create(con, {"title": "Bad", "effort": 40, "rhythm": 7})

    def check(self, **data):
        with self.db.write() as con:
            return entries.create(con, {"task": self.bath, **data}, me=1)

    def task(self):
        with self.db.read() as con:
            return tasks.list_tasks(con)[0]

    def history(self, **options):
        with self.db.read() as con:
            return entries.history(con, **options)

    def rejected(self, text, action):
        with self.assertRaisesRegex(Rejected, text):
            action()

    def test_days_change_at_local_midnight(self):
        # 23:30 UTC ist in Berlin schon der nächste Tag.
        self.check(finished_at="2026-03-09T23:30:00+00:00")
        self.assertEqual(self.task()["done_days_ago"], 0)
        self.now = datetime(2026, 3, 16, 22, 59, tzinfo=UTC)
        self.assertEqual(self.task()["due_in"], 1)
        self.now = datetime(2026, 3, 16, 23, 1, tzinfo=UTC)
        self.assertEqual(self.task()["due_in"], 0)

    def test_latest_entry_counts_even_when_added_later(self):
        self.check()
        self.check(finished_at="2026-03-01T12:00:00+01:00")
        self.assertEqual(self.task()["due_in"], 7)

    def test_points_follow_effort_not_duration(self):
        entry = self.check(duration=5, persons=[1, 2])
        with self.db.write() as con:
            tasks.update(con, self.bath, {"title": "Bad", "effort": 10})
            entries.update(con, entry, {"duration": 90})
        saved = self.history()["entries"][0]
        self.assertEqual((saved["points"], saved["duration"], saved["persons"]), (40, 90, [1, 2]))

    def test_update_changes_only_what_was_sent(self):
        entry = self.check(comment="Mit Entkalken")
        with self.db.write() as con:
            entries.update(con, entry, {"persons": [2]})
        saved = self.history()["entries"][0]
        self.assertEqual((saved["comment"], saved["persons"]), ("Mit Entkalken", [2]))
        self.assertEqual(saved["finished_at"], "2026-03-10T12:00:00+00:00")

    def test_archived_task_keeps_history(self):
        self.check()
        with self.db.write() as con:
            tasks.set_archived(con, self.bath, True)
        self.assertTrue(self.task()["archived"])
        self.assertEqual(len(self.history()["entries"]), 1)
        self.rejected("archiviert", self.check)

    def test_bad_input_is_rejected(self):
        future = (NOON + timedelta(hours=1)).isoformat()
        self.rejected("Zukunft", lambda: self.check(finished_at=future))
        self.rejected("Zeitzone", lambda: self.check(finished_at="2026-03-01T12:00"))
        for moment in ("", None, 5, "0001-01-01T00:00:00+14:00"):
            self.rejected("Zeitpunkt", lambda moment=moment: self.check(finished_at=moment))
        for minutes in (0, -5, 1.5, "5", True, None):
            self.rejected("Dauer", lambda minutes=minutes: self.check(duration=minutes))
        for persons in ([], None, [99], ["1"], [[1]]):
            with self.assertRaises(Rejected):
                self.check(persons=persons)
        self.assertEqual(self.history()["entries"], [])

    def test_pages_do_not_skip_or_repeat(self):
        # Alle zur selben Sekunde: dann entscheidet die Nummer des Eintrags.
        ids = {self.check() for _ in range(entries.PAGE + 5)}
        first = self.history()
        last = first["entries"][-1]
        second = self.history(before=(last["finished_at"], last["id"]))
        self.assertTrue(first["more"])
        self.assertFalse(second["more"])
        self.assertEqual(sorted(e["id"] for e in first["entries"] + second["entries"]), sorted(ids))

    def link(self, rooms):
        with self.db.write() as con:
            tasks.link_rooms(con, rooms)
        with self.db.read() as con:
            row = tasks.find(con, self.bath)
        return row["category"], row["area"]

    def move_to(self, category):
        with self.db.write() as con:
            tasks.update(con, self.bath, {"title": "Bad", "effort": 40, "category": category})

    def test_task_follows_its_room(self):
        self.move_to("bad")
        self.assertEqual(self.link({"a1": "Bad", "a2": "Küche"}), ("Bad", "a1"))
        self.assertEqual(self.link({"a1": "Badezimmer", "a2": "Bad"}), ("Badezimmer", "a1"))
        self.assertEqual(self.link({"a2": "Bad"}), ("Badezimmer", None))

    def test_changing_the_room_is_not_undone(self):
        rooms = {"a1": "Bad", "a2": "Küche"}
        self.move_to("Bad")
        self.link(rooms)
        self.move_to("Küche")
        self.assertEqual(self.link(rooms), ("Küche", "a2"))
        self.move_to("Garage")
        self.assertEqual(self.link(rooms), ("Garage", None))
        self.move_to("")
        self.assertEqual(self.link(rooms), ("", None))

    def test_starter_set_only_when_empty(self):
        with self.db.write() as con:
            self.rejected("schon", lambda: tasks.add_starter_set(con))
            con.execute("DELETE FROM tasks")
            tasks.add_starter_set(con)
            self.assertEqual(len(tasks.list_tasks(con)), len(tasks.STARTER_SET))
