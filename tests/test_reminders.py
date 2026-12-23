import tempfile
import threading
import time
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest import mock

from hausarbeit import background, clock, entries, settings, tasks
from hausarbeit.background import Background
from hausarbeit.config import Config, load
from hausarbeit.db import Database
from hausarbeit.errors import Rejected
from hausarbeit.homeassistant import HomeAssistant

from .fake_ha import TOKEN, FakeHomeAssistant

KIM, ALEX = 1, 2


class ReminderTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.fake = FakeHomeAssistant()
        self.addCleanup(self.fake.close)
        self.db = Database(Path(tmp.name) / "t.db")
        # Mittags in der Zeitzone des Rechners, damit der Test überall gleich läuft.
        self.now = datetime(2026, 3, 10, 12).astimezone(UTC)
        patch = mock.patch.object(clock, "now", lambda: self.now)
        patch.start()
        self.addCleanup(patch.stop)
        with self.db.write() as con:
            for person, name in ((KIM, "kim"), (ALEX, "alex")):
                con.execute(
                    "INSERT INTO persons (id, ha_id, name, color, joined_at) VALUES (?, ?, ?, 1, 'x')",
                    (person, f"u-{name}", name),
                )
            self.bath = tasks.create(con, {"title": "Bad", "symbol": "🛁", "effort": 40, "rhythm": 7})
        self.save()
        self.work = Background(self.db, HomeAssistant(self.fake.url, TOKEN), "/x_hausarbeit")

    def save(self, **changes):
        phones = {str(KIM): "mobile_app_kim", str(ALEX): "mobile_app_alex"}
        with self.db.write() as con:
            settings.save(con, {"reminder_time": "18:00", "only_home": True, "phones": phones, **changes})

    def tick(self, hours=0):
        self.now += timedelta(hours=hours)
        self.work.reminders.tick()
        return [(phone.removeprefix("mobile_app_"), body) for phone, body in self.fake.take()]

    def history(self):
        with self.db.read() as con:
            return entries.history(con)["entries"]

    def press(self, message):
        self.work.reminders.on_action(message["data"]["actions"][0]["action"])

    def test_reminds_once_a_day_after_the_time(self):
        self.assertEqual(self.tick(), [])
        sent = self.tick(hours=6)
        self.assertEqual([phone for phone, _ in sent], ["kim", "alex"])
        self.assertEqual(sent[0][1]["title"], "🛁 Bad")
        self.assertEqual(sent[0][1]["message"], "Heute fällig · 40 Min.")
        self.assertEqual(sent[0][1]["data"]["clickAction"], "/x_hausarbeit")
        self.assertEqual(self.tick(hours=1), [])
        self.assertEqual(self.tick(hours=23)[0][1]["message"], "Seit gestern fällig · 40 Min.")

    def test_button_counts_once_and_clears_every_phone(self):
        kim, alex = (body for _, body in self.tick(hours=6))
        self.now += timedelta(minutes=5)
        self.press(alex)
        self.press(kim)
        self.assertEqual([entry["persons"] for entry in self.history()], [[ALEX]])
        cleared = self.tick()
        self.assertEqual({phone for phone, _ in cleared}, {"kim", "alex"})
        for _, body in cleared:
            self.assertEqual((body["message"], body["data"]["tag"]), ("clear_notification", kim["data"]["tag"]))
        self.assertEqual(self.tick(), [])

    def test_late_tap_still_counts(self):
        kim = self.tick(hours=6)[0][1]
        self.now += timedelta(hours=14)
        self.press(kim)
        self.assertEqual(self.history()[0]["finished_at"], clock.to_text(self.now))

    def test_waits_until_the_person_is_home(self):
        person = {"entity_id": "person.kim", "state": "not_home", "attributes": {"user_id": "u-kim"}}
        self.fake.states = [person]
        self.assertEqual([phone for phone, _ in self.tick(hours=6)], ["alex"])
        person["state"] = "home"
        self.assertEqual([phone for phone, _ in self.tick(hours=2)], ["kim"])
        person["state"] = "not_home"
        self.save(only_home=False)
        self.assertEqual(len(self.tick(hours=22)), 2)

    def test_many_tasks_share_one_message(self):
        with self.db.write() as con:
            for number in range(4):
                tasks.create(con, {"title": f"Aufgabe {number}", "effort": 5, "rhythm": 1})
        kim = [body for phone, body in self.tick(hours=6) if phone == "kim"]
        self.assertEqual(len(kim), 4)
        self.assertEqual(kim[3]["title"], "2 weitere Aufgaben")
        self.assertNotIn("actions", kim[3]["data"])

    def test_outage_is_caught_up(self):
        self.fake.down = True
        self.now += timedelta(hours=6)
        with self.assertRaises(OSError):
            self.work.reminders.tick()
        self.fake.down = False
        self.assertEqual(len(self.tick()), 2)

    def test_lost_phone_does_not_block_the_others(self):
        self.fake.missing = {"mobile_app_kim"}
        with self.assertLogs("hausarbeit.reminders", "WARNING"):
            self.assertEqual([phone for phone, _ in self.tick(hours=6)], ["alex"])
        with self.db.write() as con:
            entries.create(con, {"task": self.bath}, KIM)
        self.assertEqual([phone for phone, _ in self.tick()], ["alex"])

    def test_broken_phone_is_retried_without_blocking_the_others(self):
        self.fake.broken = {"mobile_app_kim"}
        self.now += timedelta(hours=6)
        with self.assertRaises(OSError):
            self.work.reminders.tick()
        self.assertEqual([phone for phone, _ in self.fake.take()], ["mobile_app_alex"])
        self.fake.broken = set()
        self.assertEqual([phone for phone, _ in self.tick()], ["kim"])

    def test_saving_after_the_time_stays_quiet_until_tomorrow(self):
        self.now += timedelta(hours=7)
        self.save(reminder_time="18:30")
        self.assertEqual(self.tick(), [])
        self.assertEqual(len(self.tick(hours=24)), 2)

    def test_reminders_can_be_turned_off(self):
        self.save(reminder_time="")
        self.assertEqual(self.tick(hours=11), [])

    def test_bad_settings_are_rejected(self):
        for changes in (
            {"reminder_time": "25:00"},
            {"reminder_time": None},
            {"only_home": 1},
            {"phones": []},
            {"phones": {str(KIM): "../../homeassistant/restart"}},
        ):
            with self.assertRaises(Rejected):
                self.save(**changes)

    def test_foreign_actions_are_ignored(self):
        for action in ("", "ALARM", "HAUSARBEIT", "HAUSARBEIT:1:1", "HAUSARBEIT:x:1:1", "HAUSARBEIT:test:99"):
            self.work.reminders.on_action(action)
        with self.assertLogs("hausarbeit.reminders", "WARNING"):
            self.work.reminders.on_action("HAUSARBEIT:99:1:1")
        self.assertEqual(self.history(), [])
        self.assertEqual(self.fake.take(), [])

    def test_sensor_shows_due_tasks(self):
        self.work.work()
        sensor = self.fake.sensors["sensor.hausarbeit_faellig"]
        self.assertEqual((sensor["state"], sensor["attributes"]["aufgaben"]), ("1", ["Bad"]))
        with self.db.write() as con:
            entries.create(con, {"task": self.bath}, KIM)
        self.work.work()
        self.assertEqual(self.fake.sensors["sensor.hausarbeit_faellig"]["state"], "0")

    def test_rooms_survive_an_outage(self):
        with self.db.write() as con:
            tasks.create(con, {"title": "Abfluss", "effort": 5, "places": ["bad"]})
        self.work.work()
        self.assertEqual(self.work.rooms, {"a1": "Bad"})
        self.work._rooms_due = 0.0
        self.fake.down = True
        with self.assertLogs("hausarbeit.background", "WARNING"):
            self.work.work()
        self.assertEqual(self.work.rooms, {"a1": "Bad"})
        with self.db.read() as con:
            self.assertEqual(tasks.list_tasks(con)[0]["places"], ["Bad"])

    def test_events_arrive_and_connection_comes_back(self):
        listener = Background(self.db, HomeAssistant(self.fake.socket_url, TOKEN))
        listener.reminders.ha = self.work.ha
        with mock.patch.object(background, "RECONNECT", 0.05):
            threading.Thread(target=listener._listen, daemon=True).start()
            kim = self.tick(hours=6)[0][1]
            self.assertTrue(self.fake.subscribed.wait(5))
            self.fake.subscribed.clear()
            with self.assertLogs("hausarbeit.background"):
                self.fake.sockets[-1].close()
                self.assertTrue(self.fake.subscribed.wait(5))
                self.wait_for(lambda: listener.connected)
            self.fake.fire(background.TAPPED, {"action": kim["data"]["actions"][0]["action"]})
            self.wait_for(self.history)
            self.fake.fire(background.TAPPED, {"action": f"HAUSARBEIT:test:{KIM}"})
            self.wait_for(lambda: self.fake.sent)
        self.assertEqual(self.history()[0]["persons"], [KIM])
        self.assertEqual(self.fake.take()[0][1]["message"], "Der Knopf funktioniert.")

    def test_failed_test_message_says_why(self):
        def attempt():
            with self.assertLogs("hausarbeit.reminders", "WARNING") as logs, self.assertRaises(Rejected) as caught:
                self.work.reminders.test(KIM)
            return str(caught.exception), logs.output[0]

        self.fake.broken = {"mobile_app_kim"}
        self.fake.reason = f"Device(s) with webhook id(s) {'ab' * 32} not connected to local push notifications"
        message, log = attempt()
        self.assertIn("dauerhafte Verbindung", message)
        self.assertIn("not connected to local push", log)
        self.assertNotIn("abab", log)
        self.fake.reason = "Etwas anderes"
        self.assertIn("Etwas anderes", attempt()[0])
        self.fake.missing = {"mobile_app_kim"}
        self.assertIn("kennt dieses Handy nicht mehr", attempt()[0])
        with mock.patch.object(self.work.ha, "notify", side_effect=TimeoutError):
            self.assertIn("nicht rechtzeitig", attempt()[0])

    def wait_for(self, condition):
        end = time.monotonic() + 5
        while not condition():
            self.assertLess(time.monotonic(), end, "zu lange gewartet")
            time.sleep(0.01)


class HomeAssistantTest(unittest.TestCase):
    def test_wrong_token_and_silence(self):
        fake = FakeHomeAssistant()
        self.addCleanup(fake.close)
        with self.assertRaises(ConnectionError):
            next(HomeAssistant(fake.socket_url, "falsch").events("a"))
        self.assertEqual(HomeAssistant(fake.url, TOKEN).phones(), ["mobile_app_alex", "mobile_app_kim"])

    def test_configuration_from_home_assistant(self):
        config = load({"DATA_DIR": "/gibt-es-nicht", "SUPERVISOR_TOKEN": TOKEN, "HOSTNAME": "ab12-hausarbeit"})
        self.assertEqual((config.panel, config.ha_token), ("/ab12_hausarbeit", TOKEN))
        self.assertNotIn(TOKEN, repr(config))
        self.assertEqual(Config(Path(".")).panel, "")
