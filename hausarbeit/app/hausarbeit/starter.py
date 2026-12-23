"""Startset: übliche Aufgaben, mit denen ein neuer Haushalt sofort loslegen kann."""

import re
from collections import defaultdict
from datetime import timedelta
from typing import NamedTuple

from . import clock, tasks
from .errors import Rejected

EVERYWHERE = "überall"  # alle Räume aus Home Assistant
SYNONYMS = {"badezimmer": "bad"}
SOON = 2  # Aufgaben bis zu diesem Rhythmus sind sofort dran


class Task(NamedTuple):
    title: str
    symbol: str
    rooms: list[str]
    effort: int  # Minuten
    rhythm: int | None  # Tage, None heißt bei Bedarf
    season: tuple[int, int] | None = None  # erster und letzter Monat


class Pack(NamedTuple):
    title: str
    chosen: bool  # vorausgewählt
    tasks: list[Task]


PACKS = [
    Pack(
        "Regelmäßig",
        chosen=True,
        tasks=[
            Task("Müll rausbringen", "🗑️", [], 10, 2),
            Task("Saugroboter reinigen", "🤖", [], 10, 7),
            Task("Toilette putzen", "🚽", ["Bad"], 5, 7),
            Task("Küche putzen", "🧽", ["Küche"], 15, 7),
            Task("Bad putzen", "🛁", ["Bad"], 30, 14),
            Task("Handtücher wechseln", "🧼", ["Bad"], 5, 14),
            Task("Böden wischen", "🪣", ["Küche", "Bad", "Flur"], 25, 30),
            Task("Staub wischen", "🪶", ["Wohnzimmer", "Schlafzimmer"], 20, 30),
            Task("Betten beziehen", "🛏️", ["Schlafzimmer"], 15, 30),
            Task("Altpapier und Altglas wegbringen", "♻️", [], 10, 30),
        ],
    ),
    Pack(
        "Seltener",
        chosen=True,
        tasks=[
            Task("Mülleimer auswaschen", "🧴", ["Küche"], 10, 60),
            Task("Türklinken und Lichtschalter abwischen", "🚪", [EVERYWHERE], 10, 60),
            Task("Dusche entkalken", "🚿", ["Bad"], 15, 60),
            Task("Kühlschrank auswischen", "🧊", ["Küche"], 20, 90),
            Task("Kaffeemaschine und Wasserkocher entkalken", "☕", ["Küche"], 15, 90),
            Task("Spülmaschine reinigen", "🫧", ["Küche"], 10, 90),
            Task("Waschmaschine reinigen", "🧦", ["Waschküche"], 10, 90),
            Task("Abflüsse reinigen", "🚰", ["Bad", "Küche"], 10, 90),
            Task("Bürsten und Filter am Saugroboter wechseln", "🔧", [], 10, 180),
            Task("Backofen reinigen", "🔥", ["Küche"], 30, 180),
            Task("Filter der Dunstabzugshaube reinigen", "💨", ["Küche"], 15, 180),
            Task("Fenster putzen", "🪟", [EVERYWHERE], 60, 180),
            Task("Sofa und Polster absaugen", "🛋️", ["Wohnzimmer"], 15, 180),
            Task("Heizkörper entstauben", "🌡️", [EVERYWHERE], 20, 365),
            Task("Lampen und Schränke abstauben", "💡", [EVERYWHERE], 30, 365),
            Task("Decken und Kissen waschen", "☁️", ["Schlafzimmer"], 30, 365),
            Task("Vorhänge waschen", "🪡", ["Wohnzimmer", "Schlafzimmer"], 45, 365),
            Task("Rauchmelder testen", "🔔", [EVERYWHERE], 10, 365),
        ],
    ),
    Pack(
        "Saison",
        chosen=False,
        tasks=[
            Task("Rasen mähen", "🌱", ["Garten"], 45, 14, (4, 10)),
            Task("Unkraut jäten", "🌿", ["Garten"], 30, 30, (4, 9)),
            Task("Balkon oder Terrasse fegen", "🧹", ["Balkon"], 15, 60, (4, 10)),
            Task("Laub harken", "🍂", ["Garten"], 30, 14, (10, 11)),
            Task("Hecke schneiden", "✂️", ["Garten"], 90, 365, (10, 11)),
            Task("Dachrinne reinigen", "🏠", ["Draußen"], 60, 365, (11, 11)),
            Task("Schnee räumen", "❄️", ["Draußen"], 20, None, (12, 3)),
        ],
    ),
    Pack(
        "Haus und Auto",
        chosen=False,
        tasks=[
            Task("Treppenhaus putzen", "🪜", ["Treppenhaus"], 20, 30),
            Task("Auto waschen und aussaugen", "🚗", [], 45, 90),
        ],
    ),
]


def overview(con, rooms: dict[str, str]) -> list[dict]:
    known = {row["title"] for row in con.execute("SELECT title FROM tasks")}
    return [
        {
            "title": pack.title,
            "chosen": pack.chosen,
            "tasks": [
                {**task._asdict(), "rooms": _find(task.rooms, rooms), "known": task.title in known}
                for task in pack.tasks
            ],
        }
        for pack in PACKS
    ]


def add(con, data: dict, rooms: dict[str, str]):
    titles = data.get("titles")
    available = {task.title: task for pack in PACKS for task in pack.tasks}
    if not isinstance(titles, list) or not titles or not all(isinstance(t, str) and t in available for t in titles):
        raise Rejected("Bitte mindestens eine Aufgabe auswählen")
    known = {row["title"] for row in con.execute("SELECT title FROM tasks")}
    chosen = [task for title, task in available.items() if title in titles and title not in known]
    today = clock.local_day(clock.now())
    for task, wait in zip(chosen, _spread(chosen), strict=True):
        data = {**task._asdict(), "season": task.season and list(task.season), "places": _find(task.rooms, rooms)}
        tasks.create(con, data, first_due=today + timedelta(days=wait))


def _spread(chosen: list[Task]) -> list[int]:
    """Verteilt die ersten Termine über den Rhythmus, damit am ersten Tag nicht alles auf einmal dran ist."""
    # Bei einer Saison bestimmt ihr Anfang den ersten Termin.
    spread = [task for task in chosen if task.rhythm and task.rhythm > SOON and not task.season]
    same_rhythm = defaultdict(list)
    for task in spread:
        same_rhythm[task.rhythm].append(task.title)
    waits = {}
    for rhythm, titles in same_rhythm.items():
        for number, title in enumerate(titles):
            waits[title] = (2 * number + 1) * rhythm // (2 * len(titles))
    return [waits.get(task.title, 0) for task in chosen]


def _find(names: list[str], rooms: dict[str, str]) -> list[str]:
    """„Bad“ findet auch „Bad OG“ und „Badezimmer“, „Küche“ aber nicht „Waschküche“."""
    if EVERYWHERE in names:
        found = list(rooms.values())
    else:
        wanted = {name.casefold() for name in names}
        words = {room: re.findall(r"\w+", room.casefold()) for room in rooms.values()}
        found = [room for room, parts in words.items() if wanted & {SYNONYMS.get(part, part) for part in parts}]
    return sorted(found, key=str.casefold)[: tasks.MAX_PLACES]
