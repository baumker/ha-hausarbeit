import base64
import json
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path
from unittest import mock

from hausarbeit import clock, entries, images, server, stats, tasks, transfer
from hausarbeit.db import MIGRATIONS, Database
from hausarbeit.errors import Rejected

KIM, ALEX = 1, 2
# Kopf eines PNG mit 4 × 4 Pixeln, mehr wird nicht geprüft.
PNG = b"\x89PNG\r\n\x1a\n" + b"\0\0\0\rIHDR" + (4).to_bytes(4) + (4).to_bytes(4)


class DataTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.db = Database(self.folder / "t.db")
        patch = mock.patch.object(clock, "now", lambda: datetime(2026, 3, 11, 12).astimezone(UTC))  # ein Mittwoch
        patch.start()
        self.addCleanup(patch.stop)
        with self.db.write() as con:
            for person, name in ((KIM, "kim"), (ALEX, "alex")):
                con.execute(
                    "INSERT INTO persons (id, ha_id, name, color, joined_at) VALUES (?, ?, ?, 1, ?)",
                    (person, name, name, "2026-01-01T00:00:00+00:00"),
                )
            self.bath = tasks.create(con, {"title": "Bad", "effort": 40, "rhythm": 7})

    def done(self, day, persons, **more):
        moment = datetime.fromisoformat(f"{day}T12:00").astimezone().isoformat()
        with self.db.write() as con:
            return entries.create(con, {"task": self.bath, "finished_at": moment, "persons": persons, **more}, KIM)

    def overview(self):
        with self.db.read() as con:
            return stats.overview(con)

    def persons(self):
        return {person["id"]: person for person in self.overview()["persons"]}

    def ranks(self, person, key):
        return tuple(self.persons()[person]["ranks"][name][key] for name in ("month", "year"))


class StatsTest(DataTest):
    def test_empty_household(self):
        result = self.overview()
        self.assertEqual((result["days"], result["since"]), ({}, None))
        for name in stats.BOARDS:
            self.assertEqual(result["boards"][name]["past"], [])
            self.assertEqual([person["ranks"][name]["level"] for person in result["persons"]], [1, 1])

    def test_points_are_shared_and_ignore_the_duration(self):
        self.done("2026-03-10", [KIM, ALEX], duration=90)
        self.done("2026-03-10", [KIM])
        self.assertEqual([self.ranks(p, "points") for p in (KIM, ALEX)], [(60, 60), (20, 20)])
        self.assertEqual(self.overview()["days"], {"2026-03-10": {KIM: 85, ALEX: 45}})

    def test_removed_entries_do_not_count(self):
        entry = self.done("2026-02-10", [KIM])
        self.assertEqual(self.ranks(KIM, "cups"), (1, 0))
        with self.db.write() as con:
            entries.set_removed(con, entry, True)
        self.assertEqual((self.ranks(KIM, "cups"), self.ranks(KIM, "points")), ((0, 0), (0, 0)))

    def test_months_and_cups(self):
        for day, persons in (
            ("2026-01-31", [KIM]),
            ("2026-02-01", [KIM]),
            ("2026-02-28", [ALEX]),
            ("2026-03-01", [ALEX]),
        ):
            self.done(day, persons)
        months = self.overview()["boards"]["month"]["past"]
        self.assertEqual([(m["period"], m["winners"]) for m in months], [("2026-02", [KIM, ALEX]), ("2026-01", [KIM])])
        self.assertEqual([self.ranks(p, "cups") for p in (KIM, ALEX)], [(2, 0), (1, 0)])
        self.assertEqual([self.ranks(p, "points") for p in (KIM, ALEX)], [(0, 80), (40, 80)])

    def test_a_new_year_starts_at_zero(self):
        for _ in range(8):
            self.done("2025-12-31", [KIM])
        self.done("2026-01-01", [ALEX])
        years = self.overview()["boards"]["year"]["past"]
        self.assertEqual(years, [{"period": "2025", "points": {KIM: 320}, "winners": [KIM]}])
        self.assertEqual([self.ranks(p, "points") for p in (KIM, ALEX)], [(0, 0), (0, 40)])
        self.assertEqual((self.ranks(KIM, "cups"), self.ranks(ALEX, "cups")), ((1, 1), (1, 0)))
        # Die Figuren aus dem alten Jahr bleiben freigeschaltet.
        self.assertEqual((self.ranks(KIM, "stage"), self.ranks(KIM, "best_stage")), ((0, 0), (5, 1)))

    def test_open_dashboards_survive_the_update(self):
        """Karten von vor 0.12.0 lesen diese Felder, bis jemand Home Assistant neu lädt."""
        self.done("2026-02-10", [KIM])
        self.done("2026-03-10", [KIM])
        result, kim = self.overview(), self.persons()[KIM]
        self.assertEqual((kim["month"], kim["points"], kim["level"], kim["stage"], kim["cups"]), (40, 80, 2, 0, 1))
        self.assertEqual((kim["level_start"], kim["level_end"]), (50, 150))
        self.assertEqual(result["months"][0]["month"], "2026-02")
        self.assertEqual(result["stages"][0]["title"], "Staubquappe")

    def test_heatmap_starts_on_a_monday(self):
        self.done("2025-09-14", [KIM])
        self.done("2025-09-15", [KIM])
        self.assertEqual(self.overview()["since"], "2025-09-15")
        self.assertEqual(self.overview()["boards"]["year"]["past"][0]["points"], {KIM: 80})

    def test_levels(self):
        for points, level, stage in ((0, 1, 0), (49, 1, 0), (50, 2, 0), (149, 2, 0), (150, 3, 1), (8550, 19, 9)):
            # Im Monat kostet alles ein Zehntel.
            for board, value in ((stats.BOARDS["year"], points), (stats.BOARDS["month"], points // 10)):
                result = stats.level(value, board)
                self.assertEqual((result["level"], result["stage"]), (level, stage), value)
                self.assertTrue(result["level_start"] <= value < result["level_end"])
        self.assertEqual(stats.level(10**6, stats.BOARDS["year"])["stage"], 9)
        starts = [stage["points"] for stage in self.overview()["boards"]["month"]["stages"]]
        self.assertEqual(starts, [0, 15, 50, 105, 180, 275, 390, 525, 680, 855])

    def test_history_adds_up_within_a_year(self):
        for day in ("2025-12-31", "2026-01-05", "2026-03-10"):
            self.done(day, [KIM])
        self.done("2026-03-10", [KIM, ALEX])
        self.assertEqual(
            [(entry["month"], entry["points"], entry["total"]) for entry in self.overview()["history"]],
            [
                ("2025-12", {KIM: 40}, {KIM: 40}),
                ("2026-01", {KIM: 40}, {KIM: 40}),
                ("2026-03", {KIM: 60, ALEX: 20}, {KIM: 100, ALEX: 20}),
            ],
        )


class ImageTest(DataTest):
    def save(self, slot, png):
        with self.db.write() as con:
            images.save(con, slot, {"png": base64.b64encode(png).decode()})

    def test_save_and_load(self):
        self.save(11, PNG)
        with self.db.read() as con:
            self.assertEqual(images.load(con, 11), PNG)
            self.assertEqual(list(images.versions(con)), [11])

    def test_every_stage_has_a_figure(self):
        slots = []
        for board in self.overview()["boards"].values():
            slots += [stage["slot"] for stage in board["stages"]] + [board["cup"]]
        self.assertEqual(slots, list(images.SLOTS))
        names = [f"/figures/{slot}.png" for slot in slots]
        self.assertEqual([name for name in server.STATIC if name.startswith("/figures/")], names)
        for name in names:
            images.check((server.WEB / name[1:]).read_bytes())

    def test_images_from_before_the_yearly_board_stay_with_the_month(self):
        self.save(4, PNG)
        self.save(15, PNG)
        result = self.overview()
        self.assertEqual(list(result["images"]), [4, 15])
        self.assertEqual(result["boards"]["month"]["stages"][3]["slot"], 4)
        self.assertEqual(result["boards"]["year"]["stages"][3]["slot"], 15)

    def test_only_small_pngs(self):
        large = PNG[:16] + (257).to_bytes(4) + PNG[20:]
        for slot, png in ((0, PNG), (23, PNG), (1, b"<svg>"), (1, b""), (1, large), (1, PNG + bytes(images.MAX_BYTES))):
            with self.assertRaises(Rejected):
                self.save(slot, png)
        with self.assertRaises(Rejected), self.db.write() as con:
            images.save(con, 1, {"png": 5})


class TransferTest(DataTest):
    def setUp(self):
        super().setUp()
        self.entry = self.done("2026-03-10", [KIM, ALEX], comment="Mit Fugen")
        with self.db.write() as con:
            images.save(con, 1, {"png": base64.b64encode(PNG).decode()})
            con.execute("UPDATE persons SET phone = 'mobile_app_kim' WHERE id = 1")
        self.export = self.current()

    def current(self):
        with self.db.read() as con:
            return json.loads(json.dumps(transfer.export(con)))

    def load(self, data):
        with self.db.write() as con:
            transfer.replace(con, data, self.folder)

    def test_round_trip(self):
        with self.db.write() as con:
            entries.set_removed(con, self.entry, True)
            tasks.create(con, {"title": "Neu", "effort": 5, "rhythm": 2, "weekdays": [0, 3]})
            con.execute("INSERT INTO reminders VALUES (1, 1)")
        changed = self.current()
        self.load(self.export)
        restored = self.current()
        for person in self.export["tables"]["persons"]:
            person["reminded_on"] = "2026-03-11"  # Der Import löst heute keine Erinnerung mehr aus.
        self.assertEqual(restored["tables"], self.export["tables"])
        self.assertEqual(json.loads((self.folder / transfer.SAFETY_COPY).read_text()), changed)
        self.load(changed)
        self.assertEqual(self.current()["tables"]["tasks"], changed["tables"]["tasks"])

    def test_older_export_is_updated(self):
        old = self.export
        old["version"] = 1
        del old["tables"]["images"], old["tables"]["settings"]
        for person in old["tables"]["persons"]:
            del person["phone"], person["reminded_on"]
        del old["tables"]["places"]
        for column in ("season_start", "season_end", "first_due", "weekdays", "month_day", "fixed_since", "planned_at"):
            del old["tables"]["tasks"][0][column]
        old["tables"]["tasks"][0]["category"] = "Bad"
        self.load(old)
        with self.db.read() as con:
            self.assertEqual(tasks.list_tasks(con)[0]["places"], ["Bad"])
        self.assertEqual(self.ranks(KIM, "points"), (20, 20))

    def test_bad_files_change_nothing(self):
        before = self.current()["tables"]

        def broken(change):
            data = json.loads(json.dumps(self.export))
            change(data)
            return data

        rows = lambda data, table: data["tables"][table][0]  # noqa: E731
        for data in (
            {},
            {"app": "hausarbeit", "version": True, "tables": {}},
            broken(lambda d: d.update(version=len(MIGRATIONS) + 1)),
            broken(lambda d: d["tables"].update(tasks=5)),
            broken(lambda d: d["tables"].update(tasks=[])),
            broken(lambda d: d["tables"].update(tasks=["x"])),
            broken(lambda d: rows(d, "persons").update({"id) --": 1})),
            broken(lambda d: rows(d, "persons").update(phone="../homeassistant/restart")),
            broken(lambda d: rows(d, "entries").update(finished_at="gestern")),
            broken(lambda d: rows(d, "entries").update(points=10**12)),
            broken(lambda d: rows(d, "entries").update(points=10**30)),
            broken(lambda d: rows(d, "tasks").update(effort="40")),
            broken(lambda d: rows(d, "tasks").update(title=None)),
            broken(lambda d: rows(d, "tasks").update(season_start=4)),
            broken(lambda d: rows(d, "tasks").update(season_start=4, season_end=13)),
            broken(lambda d: rows(d, "tasks").update(first_due="bald")),
            broken(lambda d: rows(d, "tasks").update(planned_at="2026-03-09T12:00:00+00:00")),
            broken(lambda d: rows(d, "tasks").update(planned_at="bald", first_due="2026-03-09")),
            broken(lambda d: rows(d, "tasks").update(weekdays=1)),
            broken(lambda d: rows(d, "tasks").update(weekdays=128, first_due="2026-03-09", fixed_since="2026-03-09")),
            broken(lambda d: rows(d, "tasks").update(month_day=1, first_due="2026-04-01", fixed_since="bald")),
            broken(lambda d: rows(d, "tasks").update(month_day=1, fixed_since="2026-03-09")),
            broken(lambda d: rows(d, "images").update(png="PHN2Zz4=")),
            broken(lambda d: d["tables"].update(settings=[{"name": "reminder_time", "value": "abends"}])),
        ):
            with self.assertRaises(Rejected):
                self.load(data)
        self.assertEqual(self.current()["tables"], before)
        self.assertFalse((self.folder / transfer.SAFETY_COPY).exists())
