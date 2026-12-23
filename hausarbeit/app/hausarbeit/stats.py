"""Auswertung. Alles wird aus dem Verlauf berechnet, damit Rückgängig und Nachtragen immer stimmen."""

import math
from collections import defaultdict
from datetime import datetime, timedelta

from . import clock, images
from .persons import list_persons

WEEKS = 26  # so weit reicht die Heatmap zurück
STAGES = (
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
)
LEVELS_PER_STAGE = 2


def overview(con) -> dict:
    today = clock.local_day(clock.now())
    this_month = today.isoformat()[:7]
    first_day = (today - timedelta(days=today.weekday(), weeks=WEEKS - 1)).isoformat()
    total = defaultdict(float)
    months = defaultdict(lambda: defaultdict(float))
    days = defaultdict(lambda: defaultdict(float))
    # Wer etwas zusammen macht, teilt sich Punkte und Minuten.
    for row in con.execute(
        "SELECT e.finished_at, h.person, 1.0 * e.points / n.count AS points, 1.0 * e.duration / n.count AS minutes"
        " FROM entries e JOIN helpers h ON h.entry = e.id"
        " JOIN (SELECT entry, COUNT(*) AS count FROM helpers GROUP BY entry) n ON n.entry = e.id"
        " WHERE e.removed_at IS NULL"
    ):
        day = clock.local_day(datetime.fromisoformat(row["finished_at"])).isoformat()
        total[row["person"]] += row["points"]
        months[day[:7]][row["person"]] += row["points"]
        if day >= first_day:
            days[day][row["person"]] += row["minutes"]

    past = [_month(month, points) for month, points in sorted(months.items(), reverse=True) if month < this_month]
    return {
        "today": today.isoformat(),
        "weeks": WEEKS,
        "since": min(days, default=None),
        "stages": [{"title": title, "level": 1 + number * LEVELS_PER_STAGE} for number, title in enumerate(STAGES)],
        "persons": [
            {
                **person,
                **level(round(total[person["id"]])),
                "month": round(months[this_month][person["id"]]),
                "cups": sum(person["id"] in month["winners"] for month in past),
            }
            for person in list_persons(con)
        ],
        "months": past,
        "days": {day: _rounded(minutes) for day, minutes in days.items()},
        "images": images.versions(con),
    }


def level(points: int) -> dict:
    """Jedes Level kostet 100 Punkte mehr als das vorige."""
    number = (1 + math.isqrt(1 + 4 * (points // 50))) // 2
    return {
        "points": points,
        "level": number,
        "stage": min((number - 1) // LEVELS_PER_STAGE, len(STAGES) - 1),
        "level_start": _start(number),
        "level_end": _start(number + 1),
    }


def _start(number: int) -> int:
    return 50 * number * (number - 1)


def _month(month: str, points: dict) -> dict:
    points = _rounded(points)
    best = max(points.values())
    # Bei Gleichstand bekommen alle Ersten einen Pokal.
    return {"month": month, "points": points, "winners": [person for person, value in points.items() if value == best]}


def _rounded(values: dict) -> dict:
    return {person: round(value) for person, value in values.items()}
