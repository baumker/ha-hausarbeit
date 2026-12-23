"""Startset: übliche Aufgaben, mit denen ein neuer Haushalt sofort loslegen kann."""

from . import tasks
from .errors import Rejected

EVERYWHERE = "überall"  # alle Räume aus Home Assistant

# Titel, Symbol, Räume oder Bereiche, Minuten, Rhythmus in Tagen (None = bei Bedarf)
TASKS = [
    ("Abwaschen", "🍽️", ["Küche"], 15, 1),
    ("Küche wischen", "🧽", ["Küche"], 15, 7),
    ("Kühlschrank auswischen", "🧊", ["Küche"], 20, 30),
    ("Bad putzen", "🛁", ["Bad"], 40, 7),
    ("Handtücher wechseln", "🧼", ["Bad"], 5, 7),
    ("Staubsaugen", "🧹", [EVERYWHERE], 25, 7),
    ("Staub wischen", "🪶", [EVERYWHERE], 20, 14),
    ("Fenster putzen", "🪟", [EVERYWHERE], 60, 90),
    ("Wäsche waschen", "🧺", ["Wäsche"], 20, 4),
    ("Betten beziehen", "🛏️", ["Schlafzimmer"], 20, 14),
    ("Müll rausbringen", "🗑️", ["Sonstiges"], 5, 3),
    ("Einkaufen", "🛒", ["Sonstiges"], 45, None),
]


def add(con, rooms: dict[str, str]):
    if con.execute("SELECT 1 FROM tasks LIMIT 1").fetchone():
        raise Rejected("Es gibt schon Aufgaben", 409)
    for title, symbol, places, effort, rhythm in TASKS:
        places = [name for place in places for name in _find(place, list(rooms.values()))]
        tasks.create(con, {"title": title, "symbol": symbol, "places": places, "effort": effort, "rhythm": rhythm})


def _find(place: str, rooms: list[str]) -> list[str]:
    """Passende Räume in Home Assistant, zu „Bad“ etwa auch „Badezimmer“ und „Gäste-Bad“."""
    if place == EVERYWHERE:
        return rooms[: tasks.MAX_PLACES] or ["Wohnung"]
    return [room for room in rooms if place.casefold() in room.casefold()] or [place]
