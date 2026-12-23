import os
import tempfile
import time
import unittest
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from unittest import mock

from hausarbeit import clock, entries, starter, tasks
from hausarbeit.db import Database
from hausarbeit.errors import Rejected

NOON = datetime(2026, 3, 10, 12, tzinfo=UTC)


class DueDateTest(unittest.TestCase):
    def test_due_date(self):
        added = date(2026, 3, 1)
        self.assertIsNone(tasks.due_date(None, date(2026, 3, 5), added))
        self.assertEqual(tasks.due_date(7, None, added), added)
        self.assertEqual(tasks.due_date(7, date(2026, 2, 26), added), date(2026, 3, 5))

    def test_due_date_in_season(self):
        lawn, winter = (4, 10), (12, 3)
        for due, season, today, expected in (
            (date(2026, 7, 1), None, date(2027, 1, 1), date(2026, 7, 1)),
            (date(2026, 7, 1), lawn, date(2026, 7, 9), date(2026, 7, 1)),
            (date(2026, 11, 5), lawn, date(2026, 10, 25), date(2027, 4, 1)),
            (date(2026, 9, 15), lawn, date(2026, 11, 1), date(2027, 4, 1)),
            (date(2026, 9, 15), lawn, date(2027, 4, 5), date(2027, 4, 1)),
            (date(2024, 9, 15), lawn, date(2027, 4, 5), date(2027, 4, 1)),
            (date(2026, 12, 20), winter, date(2027, 3, 31), date(2026, 12, 20)),
            (date(2026, 12, 20), winter, date(2027, 4, 1), date(2027, 12, 1)),
            (date(2027, 11, 15), (11, 11), date(2027, 11, 1), date(2027, 11, 15)),
            (date(2027, 12, 1), (12, 12), date(2027, 12, 31), date(2027, 12, 1)),
            (date(2026, 12, 1), (12, 12), date(2027, 1, 1), date(2027, 12, 1)),
        ):
            self.assertEqual(tasks.due_in_season(due, season, today), expected, (due, season, today))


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
            return {row["name"]: row["area"] for row in con.execute("SELECT * FROM places")}

    def move_to(self, *places):
        with self.db.write() as con:
            tasks.update(con, self.bath, {"title": "Bad", "effort": 40, "places": list(places)})

    def test_task_follows_its_rooms(self):
        self.move_to("bad", "Küche", "Wäsche")
        self.assertEqual(self.link({"a1": "Bad", "a2": "Küche"}), {"Bad": "a1", "Küche": "a2", "Wäsche": None})
        self.assertEqual(
            self.link({"a1": "Badezimmer", "a2": "Bad"}), {"Badezimmer": "a1", "Bad": "a2", "Wäsche": None}
        )
        self.assertEqual(self.link({"a2": "Bad"}), {"Badezimmer": None, "Bad": "a2", "Wäsche": None})
        self.assertEqual(self.task()["places"], ["Bad", "Badezimmer", "Wäsche"])

    def test_rooms_with_the_same_new_name_are_merged(self):
        self.move_to("Bad", "Dusche")
        self.link({"a1": "Bad"})
        self.assertEqual(self.link({"a1": "Dusche"}), {"Dusche": "a1"})

    def test_changing_the_rooms_is_not_undone(self):
        rooms = {"a1": "Bad", "a2": "Küche"}
        self.move_to("Bad")
        self.link(rooms)
        self.move_to("Küche", "Garage")
        self.assertEqual(self.link(rooms), {"Küche": "a2", "Garage": None})
        self.move_to()
        self.assertEqual(self.link(rooms), {})

    def test_bad_places_are_rejected(self):
        self.move_to("Bad", "bad ")
        self.assertEqual(len(self.task()["places"]), 1)
        for places in ("Bad", [5], [""], ["x" * 101], [str(n) for n in range(51)]):
            with self.assertRaises(Rejected), self.db.write() as con:
                tasks.create(con, {"title": "Neu", "effort": 5, "places": places})

    def test_season_can_be_changed(self):
        with self.db.write() as con:
            for season, stored in (([4, 10], (4, 10)), ([1, 12], None), ([5, 4], None), (None, None)):
                tasks.update(con, self.bath, {"title": "Bad", "effort": 40, "rhythm": 7, "season": season})
                self.assertEqual(tasks.list_tasks(con)[0]["season"], stored)
            for season in ([4], [0, 3], [4, 13], ["4", 5], 4):
                with self.assertRaises(Rejected):
                    tasks.create(con, {"title": "Neu", "effort": 5, "season": season})

    def test_out_of_season_is_not_due(self):
        with self.db.write() as con:
            tasks.update(con, self.bath, {"title": "Rasen", "effort": 40, "rhythm": 14, "season": [4, 10]})
            tasks.create(con, {"title": "Schnee", "effort": 5, "season": [12, 3]})
            lawn, snow = tasks.list_tasks(con)
            self.assertEqual((lawn["in_season"], lawn["due_in"]), (False, 22))  # 10. März bis 1. April
            self.assertEqual((snow["in_season"], snow["due_in"]), (True, None))
            self.assertEqual(tasks.list_due(con), [])
            self.now = NOON + timedelta(days=22)
            self.assertEqual([task["title"] for task in tasks.list_due(con)], ["Rasen"])

    def add_starter(self, titles, rooms=None):
        with self.db.write() as con:
            starter.add(con, {"titles": titles}, rooms or {})
            return {task["title"]: task for task in tasks.list_tasks(con)}

    def test_starter_set_uses_the_rooms(self):
        names = ["Badezimmer", "Gäste-Bad", "Waschküche", "Küche EG", "Gartenhaus"]
        added = self.add_starter(
            ["Bad putzen", "Küche putzen", "Rasen mähen", "Fenster putzen"], dict(enumerate(names))
        )
        places = {title: task["places"] for title, task in added.items()}
        self.assertEqual(places["Bad putzen"], ["Badezimmer", "Gäste-Bad"])
        self.assertEqual(places["Küche putzen"], ["Küche EG"])
        self.assertEqual(places["Rasen mähen"], [])
        self.assertEqual(places["Fenster putzen"], sorted(names, key=str.casefold))

    def test_starter_set_spreads_the_first_dates(self):
        titles = [task.title for pack in starter.PACKS for task in pack.tasks]
        self.assertEqual(len(set(titles)), len(titles))
        added = self.add_starter(titles)
        self.assertEqual(len(added), len(titles) + 1)
        self.assertEqual([added[t]["due_in"] for t in titles[:4]], [0, 1, 3, 5])
        self.assertEqual(added["Rasen mähen"]["due_in"], 22)
        self.assertLess(sum(task["due_in"] == 0 for task in added.values()), 4)
        with self.db.write() as con:
            task = added["Rauchmelder testen"]
            tasks.update(con, task["id"], {"title": "Rauchmelder testen", "effort": 5, "rhythm": 7})
            changed = {task["title"]: task for task in tasks.list_tasks(con)}
        self.assertEqual(changed["Rauchmelder testen"]["due_in"], 7)

    def test_starter_set_skips_what_exists(self):
        self.add_starter(["Bad putzen"])
        self.assertEqual(len(self.add_starter(["Bad putzen", "Küche putzen"])), 3)
        with self.db.read() as con:
            known = [task["title"] for pack in starter.overview(con, {}) for task in pack["tasks"] if task["known"]]
        self.assertEqual(known, ["Küche putzen", "Bad putzen"])
        for titles in ([], None, ["Gibt es nicht"], [["x"]]):
            self.rejected("auswählen", lambda titles=titles: self.add_starter(titles))
