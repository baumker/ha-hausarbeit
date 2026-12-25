from datetime import datetime

from hausarbeit import achievements, entries, images, server, stats, tasks

from .test_stats import ALEX, KIM, DataTest


class AchievementTest(DataTest):
    def at(self, moment, persons=(KIM,), task=None, **more):
        finished_at = datetime.fromisoformat(moment).astimezone().isoformat()
        with self.db.write() as con:
            data = {"task": task or self.bath, "finished_at": finished_at, "persons": list(persons), **more}
            return entries.create(con, data, KIM)

    def task(self, title, places=()):
        with self.db.write() as con:
            return tasks.create(con, {"title": title, "effort": 10, "rhythm": 7, "places": list(places)})

    def own(self, person=KIM, months=()):
        with self.db.read() as con:
            return {item["id"]: item for item in achievements.overview(con, person, list(months))}

    def found(self, person=KIM):
        return {name for name, item in self.own(person).items() if item["step"]}

    def test_new_person_sees_no_secrets(self):
        own = self.own()
        self.assertEqual(len(own), 12)
        self.assertFalse(any(item["secret"] or item["step"] or item["value"] for item in own.values()))

    def test_first_entry_and_undo(self):
        entry = self.at("2026-03-10T12:00")
        self.assertEqual(self.found(), {"quappe"})
        self.assertEqual(self.own()["quappe"]["day"], "2026-03-10")
        self.assertEqual(self.found(ALEX), set())
        with self.db.write() as con:
            entries.set_removed(con, entry, True)
        self.assertEqual(self.found(), set())

    def test_steps_remember_the_day(self):
        for day in range(1, 11):
            self.at(f"2026-02-{day:02}T12:00")
        item = self.own()["haken"]
        self.assertEqual(
            (item["step"], item["value"], item["goal"], item["day"], item["text"]),
            (1, 10, 50, "2026-02-10", "Erledige 50 Aufgaben"),
        )

    def test_weeks_in_a_row(self):
        for day in ("2026-02-04", "2026-02-15", "2026-02-16", "2026-02-22", "2026-02-23"):
            self.at(f"{day}T12:00")
        item = self.own()["flamme"]
        self.assertEqual((item["step"], item["value"], item["day"]), (1, 0, "2026-02-23"))  # letzte Woche war leer
        self.at("2026-03-02T12:00")
        self.assertEqual(self.own()["flamme"]["value"], 5)

    def test_week_row_survives_new_year(self):
        for day in ("2025-12-28", "2025-12-29", "2026-01-05"):
            self.at(f"{day}T12:00")
        self.assertEqual(self.own()["flamme"]["day"], None)
        self.at("2026-01-12T12:00")
        self.assertEqual(self.own()["flamme"]["day"], "2026-01-12")

    def test_rooms_count_only_for_tasks_with_one_room(self):
        self.at("2026-03-10T12:00", task=self.task("Saugen", ["Bad", "Flur", "Küche"]))
        self.assertEqual(self.own()["tuer"]["value"], 0)
        for room in ("Bad", "Flur", "Bad"):
            self.at("2026-03-10T12:00", task=self.task(f"{room} wischen", [room]))
        item = self.own()["tuer"]
        self.assertEqual((item["value"], item["step"]), (2, 1))

    def test_shared_time_and_team(self):
        for day in range(1, 6):
            self.at(f"2026-02-{day:02}T12:00", (KIM, ALEX), duration=120)
        self.assertLessEqual({"team", "eimer", "sanduhr"}, self.found(ALEX))
        self.assertEqual(self.own(ALEX)["sanduhr"]["value"], 5)

    def test_different_tasks_and_many_on_one_day(self):
        for number in range(5):
            self.at("2026-03-10T12:00", task=self.task(f"Aufgabe {number}"))
        self.assertLessEqual({"stern", "blitz"}, self.found())

    def test_times_of_day(self):
        for moment, expected in (
            ("03:59", "mond"),
            ("04:00", "sonne"),
            ("06:59", "sonne"),
            ("07:00", None),
            ("22:00", "mond"),
        ):
            entry = self.at(f"2026-03-09T{moment}")
            self.assertEqual(self.found() - {"quappe"}, {expected} - {None}, moment)
            with self.db.write() as con:
                entries.set_removed(con, entry, True)

    def test_cups(self):
        months = [{"period": "2026-02", "winners": [KIM, ALEX]}, {"period": "2025-12", "winners": [ALEX]}]
        self.assertEqual(self.own(KIM, months)["pokal"]["day"], "2026-02-28")
        item = self.own(ALEX, months)["pokal"]
        self.assertEqual((item["value"], item["step"], item["day"]), (2, 1, "2025-12-31"))

    def test_secrets(self):
        for moments, secret in (
            (("2026-03-10T08:00", "2026-03-10T20:00"), "dejavu"),
            (("2026-02-13T12:00",), "freitag"),
            (("2025-12-26T12:00",), "weihnachten"),
            (("2024-02-29T12:00",), "schalttag"),
            (("2026-01-01T12:00", "2026-01-31T12:00"), "winterschlaf"),
            (("2026-03-10T00:59",), "geisterstunde"),
            (("2026-03-10T13:37",), "elite"),
            (tuple(f"2026-03-{day:02}T12:00" for day in range(2, 9)), "woche"),
        ):
            ids = [self.at(moment) for moment in moments]
            self.assertEqual([name for name, item in self.own().items() if item["secret"]], [secret])
            with self.db.write() as con:
                for entry in ids:
                    entries.set_removed(con, entry, True)

    def test_every_secret_is_tested_and_has_a_picture(self):
        self.assertEqual(sum(achievement.secret for achievement in achievements.ALL), 8)
        for name in achievements.PICTURES:
            images.check((server.WEB / server.STATIC[f"/badges/{name}.png"][0]).read_bytes())
        files = {path.stem for path in (server.WEB / "badges").iterdir()}
        self.assertEqual(files, set(achievements.PICTURES))

    def test_cups_come_from_the_ranking(self):
        self.at("2026-02-10T12:00")
        with self.db.read() as con:
            past = stats.overview(con)["boards"]["month"]["past"]
        self.assertEqual(self.own(KIM, past)["pokal"]["day"], "2026-02-28")
