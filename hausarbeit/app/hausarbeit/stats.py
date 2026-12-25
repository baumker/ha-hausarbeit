"""Auswertung. Alles wird aus dem Verlauf berechnet, damit Rückgängig und Nachtragen immer stimmen."""

import math
from collections import defaultdict
from datetime import datetime, timedelta
from typing import NamedTuple

from . import clock, images
from .persons import list_persons

WEEKS = 26  # so weit reicht die Heatmap zurück
LEVELS_PER_STAGE = 2


class Board(NamedTuple):
    """Eine Rangliste, die regelmäßig neu startet, mit eigenen Leveln und Figuren."""

    length: int  # so viele Zeichen eines Tages wie „2026-12-23“ benennen den Zeitraum
    step: int  # so viele Punkte kostet ein Level mehr als das vorige
    first_slot: int  # Platz des ersten Bilds, nach den Stufen kommt der Pokal
    stages: tuple[str, ...]


BOARDS = {
    "month": Board(
        7,
        5,
        1,
        (
            "Staubquappe",
            "Krümeljäger",
            "Lappenlehrling",
            "Besenknappe",
            "Wäscheritter",
            "Schrubbmagier",
            "Müllbezwinger",
            "Küchenkommandant",
            "Putzpaladin",
            "Haushaltslegende",
        ),
    ),
    "year": Board(
        4,
        50,
        12,
        (
            "Sternenlaich",
            "Krümelkadett",
            "Mondwischer",
            "Raketenputzer",
            "Saugonaut",
            "Kometenkehrer",
            "Planetenpfleger",
            "Galaxiengärtner",
            "Sternenadmiral",
            "Kosmoskaiser",
        ),
    ),
}


def overview(con) -> dict:
    today = clock.local_day(clock.now())
    first_day = (today - timedelta(days=today.weekday(), weeks=WEEKS - 1)).isoformat()
    periods = {name: defaultdict(lambda: defaultdict(float)) for name in BOARDS}
    days = defaultdict(lambda: defaultdict(float))
    # Wer etwas zusammen macht, teilt sich Punkte und Minuten.
    for row in con.execute(
        "SELECT e.finished_at, h.person, 1.0 * e.points / n.count AS points, 1.0 * e.duration / n.count AS minutes"
        " FROM entries e JOIN helpers h ON h.entry = e.id"
        " JOIN (SELECT entry, COUNT(*) AS count FROM helpers GROUP BY entry) n ON n.entry = e.id"
        " WHERE e.removed_at IS NULL"
    ):
        day = clock.local_day(datetime.fromisoformat(row["finished_at"])).isoformat()
        for name, board in BOARDS.items():
            periods[name][day[: board.length]][row["person"]] += row["points"]
        if day >= first_day:
            days[day][row["person"]] += row["minutes"]

    persons = list_persons(con)
    boards = {name: _board(board, periods[name], today.isoformat()) for name, board in BOARDS.items()}
    ranks = {
        person["id"]: {
            name: _rank(board, periods[name], today.isoformat(), boards[name]["past"], person["id"])
            for name, board in BOARDS.items()
        }
        for person in persons
    }
    return {
        "today": today.isoformat(),
        "weeks": WEEKS,
        "since": min(days, default=None),
        "boards": boards,
        "history": _history(periods["month"]),
        "persons": [{**person, "ranks": ranks[person["id"]], **_before_012(ranks[person["id"]])} for person in persons],
        "days": {day: _rounded(minutes) for day, minutes in days.items()},
        "images": images.versions(con),
        "stages": boards["month"]["stages"],  # wie _before_012
        "months": [{**past, "month": past["period"]} for past in boards["month"]["past"]],  # wie _before_012
    }


def _before_012(ranks: dict) -> dict:
    """Dashboards, die beim Update offen sind, laufen bis zum Neuladen mit den Karten von vor 0.12.0 weiter."""
    return {**ranks["year"], "month": ranks["month"]["points"], "cups": ranks["month"]["cups"]}


def level(points: int, board: Board) -> dict:
    """Jedes Level kostet board.step Punkte mehr als das vorige."""
    number = (1 + math.isqrt(1 + 8 * points // board.step)) // 2
    return {
        "points": points,
        "level": number,
        "stage": min((number - 1) // LEVELS_PER_STAGE, len(board.stages) - 1),
        "level_start": _start(number, board),
        "level_end": _start(number + 1, board),
    }


def _start(number: int, board: Board) -> int:
    return board.step * number * (number - 1) // 2


def _board(board: Board, periods: dict, today: str) -> dict:
    current = today[: board.length]
    return {
        "stages": [
            {
                "title": title,
                "level": 1 + number * LEVELS_PER_STAGE,
                "points": _start(1 + number * LEVELS_PER_STAGE, board),
                "slot": board.first_slot + number,
            }
            for number, title in enumerate(board.stages)
        ],
        "cup": board.first_slot + len(board.stages),
        "past": [_past(name, points) for name, points in sorted(periods.items(), reverse=True) if name < current],
    }


def _history(months: dict) -> list[dict]:
    """Je Monat die Punkte und der Stand im Jahr. Monate ohne Einträge fehlen."""
    history = []
    totals = defaultdict(lambda: defaultdict(float))
    for month, points in sorted(months.items()):
        total = totals[month[:4]]
        for person, value in points.items():
            total[person] += value
        history.append({"month": month, "points": _rounded(points), "total": _rounded(total)})
    return history


def _rank(board: Board, periods: dict, today: str, past: list[dict], person: int) -> dict:
    points = {name: round(values.get(person, 0)) for name, values in periods.items()}
    return {
        **level(points.get(today[: board.length], 0), board),
        # Einmal freigeschaltete Figuren bleiben in der Sammlung, auch wenn die Punkte neu starten.
        "best_stage": max((level(value, board)["stage"] for value in points.values()), default=0),
        "cups": sum(person in period["winners"] for period in past),
    }


def _past(period: str, points: dict) -> dict:
    points = _rounded(points)
    best = max(points.values())
    # Bei Gleichstand bekommen alle Ersten einen Pokal.
    return {
        "period": period,
        "points": points,
        "winners": [person for person, value in points.items() if value == best],
    }


def _rounded(values: dict) -> dict:
    return {person: round(value) for person, value in values.items()}
