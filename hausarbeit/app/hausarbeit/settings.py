"""Einstellungen, die für alle gelten, und das Handy jeder Person."""

import re

from . import clock
from .errors import Rejected
from .homeassistant import PHONE

TIME = re.compile(r"(([01][0-9]|2[0-3]):[0-5][0-9])?")  # leer heißt: keine Erinnerungen
DEFAULTS = {"reminder_time": "18:00", "only_home": "1"}


def load(con) -> dict:
    saved = {**DEFAULTS, **{row["name"]: row["value"] for row in con.execute("SELECT name, value FROM settings")}}
    phones = {row["id"]: row["phone"] for row in con.execute("SELECT id, phone FROM persons WHERE phone IS NOT NULL")}
    return {"reminder_time": saved["reminder_time"], "only_home": saved["only_home"] == "1", "phones": phones}


def save(con, data: dict):
    time = data.get("reminder_time")
    if not isinstance(time, str) or not TIME.fullmatch(time):
        raise Rejected("Uhrzeit ist ungültig")
    if not isinstance(data.get("only_home"), bool):
        raise Rejected("„Nur zu Hause“ ist ungültig")
    phones = data.get("phones")
    if not isinstance(phones, dict):
        raise Rejected("Handys sind ungültig")
    before = load(con)
    now = clock.now().astimezone()
    for name, value in (("reminder_time", time), ("only_home", str(int(data["only_home"])))):
        con.execute("INSERT OR REPLACE INTO settings (name, value) VALUES (?, ?)", (name, value))
    for row in con.execute("SELECT id FROM persons").fetchall():
        phone = phones.get(str(row["id"])) or None
        if phone is not None and (not isinstance(phone, str) or not PHONE.fullmatch(phone)):
            raise Rejected("Dieses Handy gibt es nicht")
        con.execute("UPDATE persons SET phone = ? WHERE id = ?", (phone, row["id"]))
        # Ist die Uhrzeit heute schon vorbei, soll das Speichern keine Nachrichten auslösen.
        changed = time != before["reminder_time"] or phone != before["phones"].get(row["id"])
        if changed:
            passed = bool(time) and now.strftime("%H:%M") >= time
            day = now.date().isoformat() if passed else None
            con.execute("UPDATE persons SET reminded_on = ? WHERE id = ?", (day, row["id"]))
