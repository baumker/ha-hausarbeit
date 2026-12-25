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
from hausarbeit.schedule import Schedule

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


class FixedDatesTest(unittest.TestCase):
    """Im März 2026 ist der 2., 9., 16., 23. und 30. ein Montag."""

    def dates(self, schedule, count):
        day, found = schedule.start - timedelta(days=1), []
        for _ in range(count):
            day = schedule.after(day)
            found.append(day)
            self.assertEqual(schedule.until(day), day)
        for earlier, later in zip(found, found[1:], strict=False):
            self.assertEqual(schedule.until(later - timedelta(days=1)), earlier)
        return [f"{day:%d.%m.%y}" for day in found]

    def test_weekdays(self):
        start = date(2026, 3, 9)
        self.assertEqual(self.dates(Schedule(1, (0, 3), None, start), 3), ["09.03.26", "12.03.26", "16.03.26"])
        self.assertEqual(self.dates(Schedule(2, (0,), None, start), 3), ["09.03.26", "23.03.26", "06.04.26"])
        self.assertEqual(self.dates(Schedule(3, (1, 6), None, start), 3), ["10.03.26", "15.03.26", "31.03.26"])

    def test_day_of_month(self):
        start = date(2026, 12, 31)
        self.assertEqual(self.dates(Schedule(1, (), 31, start), 4), ["31.12.26", "31.01.27", "28.02.27", "31.03.27"])
        self.assertEqual(self.dates(Schedule(3, (), 1, date(2026, 11, 1)), 3), ["01.11.26", "01.02.27", "01.05.27"])
        self.assertEqual(self.dates(Schedule(12, (), 29, date(2027, 2, 28)), 2), ["28.02.27", "29.02.28"])

    def test_what_checking_off_counts_for(self):
        monday = Schedule(1, (0,), None, date(2026, 3, 9))
        for done, expected in (
            ([], 9),  # bleibt überfällig, bis jemand abhakt
            ([9], 16),
            ([7], 16),  # etwas früher gilt schon
            ([4], 9),  # zu früh, der letzte Termin liegt näher
            ([13], 16),  # zu spät verschiebt den nächsten nicht
            ([15], 16),
            ([9, 9], 16),
            ([9, 10], 16),
            ([9, 14], 23),
            ([14, 9], 23),
            ([9, 14, 15], 23),
            ([24], 30),  # holt alles Verpasste auf einmal nach
        ):
            days = [date(2026, 3, day) for day in done]
            self.assertEqual(tasks.fixed_due(monday, days, None, date(2026, 3, 25)), date(2026, 3, expected), done)

    def test_season(self):
        lawn = (4, 10)
        monday = Schedule(1, (0,), None, date(2026, 3, 9))
        first = date(2026, 4, 6)
        self.assertEqual(tasks.fixed_due(monday, [], lawn, date(2026, 3, 9)), first)
        self.assertEqual(tasks.fixed_due(monday, [date(2026, 4, 4)], lawn, date(2026, 4, 5)), date(2026, 4, 13))
        self.assertEqual(tasks.fixed_due(monday, [date(2026, 10, 26)], lawn, date(2026, 10, 27)), date(2027, 4, 5))
        self.assertEqual(tasks.fixed_due(monday, [date(2026, 9, 7)], lawn, date(2026, 11, 1)), date(2027, 4, 5))
        yearly = Schedule(12, (), 15, date(2027, 1, 15))
        self.assertIsNone(tasks.fixed_due(yearly, [], lawn, date(2026, 3, 9)))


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

    def change(self, **data):
        with self.db.write() as con:
            tasks.update(con, self.bath, {"title": "Bad", "effort": 40, **data})
        return self.task()

    def test_fixed_weekdays(self):
        # NOON ist ein Dienstag.
        self.check(finished_at="2026-03-08T12:00:00+01:00")
        task = self.change(rhythm=1, weekdays=[3, 0, 3])
        self.assertEqual((task["weekdays"], task["starts"], task["due_in"]), ([0, 3], "2026-03-12", 2))
        self.now = NOON + timedelta(days=2)
        self.check()
        self.assertEqual((self.task()["due_in"], self.task()["cycle"]), (4, 4))
        self.now = NOON + timedelta(days=8)
        self.assertEqual(self.task()["due_in"], -2)
        self.assertEqual(self.change(title="Bad oben", rhythm=1, weekdays=[0, 3])["due_in"], -2)
        self.assertEqual(self.change(rhythm=1, weekdays=[4])["due_in"], 2)

    def test_done_today_counts_when_the_day_is_set_afterwards(self):
        self.check()
        self.assertEqual(self.change(rhythm=1, weekdays=[1])["due_in"], 7)

    def test_fixed_dates_every_few_weeks_or_months(self):
        self.assertEqual(self.change(rhythm=2, weekdays=[0], starts="2026-03-23")["due_in"], 13)
        self.assertEqual(self.change(rhythm=2, weekdays=[0], starts="2026-04-06")["starts"], "2026-03-23")
        self.assertEqual(self.change(rhythm=2, weekdays=[0])["starts"], "2026-03-23")
        self.assertEqual(self.change(rhythm=2, weekdays=[0], starts="2026-03-16")["due_in"], 6)
        self.assertEqual(self.change(rhythm=3, month_day=31, starts="2026-04-30")["due_in"], 51)
        self.assertEqual(self.change(rhythm=1, month_day=10)["due_in"], 0)

    def test_back_to_days_or_on_demand(self):
        self.change(rhythm=1, month_day=9)
        self.assertEqual(self.task()["due_in"], 30)
        task = self.change(rhythm=7)
        self.assertEqual((task["due_in"], task["starts"], task["month_day"], task["cycle"]), (0, None, None, 7))
        self.change(rhythm=1, weekdays=[0])
        self.assertIsNone(self.change(rhythm=None)["due_in"])

    def test_every_few_days_from_a_chosen_day(self):
        self.check()
        self.now += timedelta(minutes=1)
        self.assertEqual(self.change(rhythm=14)["due_in"], 14)
        self.assertEqual(self.change(rhythm=14, starts="2026-03-13")["due_in"], 3)
        self.assertEqual(self.change(title="Bad oben", rhythm=14)["due_in"], 3)
        self.check(finished_at="2026-03-09T12:00:00+01:00")  # nachgetragen, ändert den gewählten Tag nicht
        self.assertEqual(self.task()["due_in"], 3)
        self.now = NOON + timedelta(days=2)
        self.check()  # einen Tag früher
        self.assertEqual(self.task()["due_in"], 14)
        self.assertEqual(self.change(rhythm=14, starts="2026-03-01")["due_in"], 0)
        self.assertEqual(self.change(rhythm=1, weekdays=[0])["due_in"], 4)

    def test_new_task_from_a_chosen_day(self):
        with self.db.write() as con:
            tasks.create(con, {"title": "A", "effort": 5, "rhythm": 7, "starts": "2026-04-10"})
            self.assertEqual(tasks.list_tasks(con)[0]["due_in"], 31)

    def test_every_year(self):
        self.assertEqual(self.change(rhythm=12, month_day=29, starts="2027-02-28")["starts"], "2027-02-28")
        self.assertEqual(self.change(rhythm=12, month_day=1, starts="2026-04-01")["due_in"], 22)
        self.now = NOON + timedelta(days=30)
        self.assertEqual(self.change(title="Neu", rhythm=12, month_day=1, starts="2027-04-01")["due_in"], -8)
        self.check()
        self.assertEqual(self.task()["due_in"], 357)

    def test_bad_fixed_dates_are_rejected(self):
        for data in (
            {"weekdays": [0]},
            {"rhythm": 13, "weekdays": [0]},
            {"rhythm": 1, "weekdays": [7]},
            {"rhythm": 1, "weekdays": ["0"]},
            {"rhythm": 1, "weekdays": 3},
            {"rhythm": 1, "month_day": 0},
            {"rhythm": 1, "month_day": 32},
            {"rhythm": 1, "month_day": 1, "weekdays": [0]},
            {"rhythm": 1, "weekdays": [0], "starts": "bald"},
            {"rhythm": 1, "weekdays": [0], "starts": "9999-12-31"},
            {"rhythm": 12, "month_day": 1, "starts": "2027-01-01", "season": [4, 10]},
        ):
            with self.assertRaises(Rejected, msg=data):
                self.change(**data)
        self.assertEqual(self.task()["rhythm"], 7)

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
