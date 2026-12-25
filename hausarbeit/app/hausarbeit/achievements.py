"""Achievements. Sie werden aus dem Verlauf berechnet, darum gelten sie auch rückwirkend und nach „Rückgängig“."""

from collections import Counter
from collections.abc import Callable
from datetime import date, datetime, timedelta
from typing import NamedTuple

from . import clock

REST = 30  # Tage


class Entry(NamedTuple):
    task: int
    moment: datetime  # Ortszeit
    minutes: int
    helpers: int
    place: str | None  # nur bei Aufgaben, die zu genau einem Raum gehören

    @property
    def day(self) -> date:
        return self.moment.date()

    @property
    def week(self) -> int:
        return _week(self.day)


class Achievement(NamedTuple):
    id: str  # heißt auch das Bild
    title: str
    text: str
    limits: tuple[int, ...]  # drei sind Bronze, Silber und Gold
    # Baut eine Funktion, die einen Eintrag nach dem anderen bekommt und den neuen Stand liefert.
    start: Callable | None
    secret: bool = False


def _count(value):
    def start():
        total = 0

        def add(entry):
            nonlocal total
            total += value(entry)
            return total

        return add

    return start


def _different(value):
    def start():
        seen = set()

        def add(entry):
            if (found := value(entry)) is not None:
                seen.add(found)
            return len(seen)

        return add

    return start


def _most(value):
    """Wie oft höchstens dasselbe vorkam."""

    def start():
        counts = Counter()

        def add(entry):
            counts[value(entry)] += 1
            return counts[value(entry)]

        return add

    return start


def _weeks_in_a_row():
    last, row = None, 0

    def add(entry):
        nonlocal last, row
        if entry.week != last:
            row = row + 1 if last == entry.week - 1 else 1
            last = entry.week
        return row

    return add


def _days_of_a_week():
    week, days = None, set()

    def add(entry):
        nonlocal week, days
        if entry.week != week:
            week, days = entry.week, set()
        days.add(entry.day)
        return len(days)

    return add


def _after_a_rest():
    last = None

    def add(entry):
        nonlocal last
        rested = last is not None and (entry.day - last).days >= REST
        last = entry.day
        return int(rested)

    return add


def _once(condition):
    return _count(lambda entry: int(condition(entry)))


ALL = (
    Achievement("quappe", "Erster Hüpfer", "Erledige deine erste Aufgabe", (1,), _count(lambda e: 1)),
    Achievement("haken", "Fleißiger Frosch", "Erledige {} Aufgaben", (10, 50, 250), _count(lambda e: 1)),
    Achievement("flamme", "Dranbleiber", "Erledige {} Wochen in Folge jede Woche etwas", (4, 12, 26), _weeks_in_a_row),
    Achievement(
        "sanduhr",
        "Zeitopfer",
        "Arbeite insgesamt {} Stunden im Haushalt",
        (5, 25, 100),
        _count(lambda e: e.minutes / e.helpers / 60),
    ),
    Achievement(
        "tuer",
        "Zimmerreise",
        "Erledige etwas in {} Räumen. Es zählen Aufgaben, die zu genau einem Raum gehören",
        (2, 4, 6),
        _different(lambda e: e.place),
    ),
    Achievement("stern", "Alleskönner", "Erledige {} verschiedene Aufgaben", (5, 10, 20), _different(lambda e: e.task)),
    Achievement(
        "team", "Teichgemeinschaft", "Erledigt {} Mal etwas zusammen", (5, 20, 50), _once(lambda e: e.helpers > 1)
    ),
    Achievement("pokal", "Pokalsammler", "Hol dir {} Mal den Pokal für einen Monat", (1, 3, 6), None),
    Achievement("blitz", "Putzanfall", "Erledige {} Aufgaben an einem Tag", (3,), _most(lambda e: e.day)),
    Achievement(
        "eimer", "Endgegner", "Arbeite mindestens 1 Stunde an einer Aufgabe", (1,), _once(lambda e: e.minutes >= 60)
    ),
    Achievement(
        "sonne", "Frühquappe", "Erledige etwas zwischen 4 und 7 Uhr", (1,), _once(lambda e: 4 <= e.moment.hour < 7)
    ),
    Achievement(
        "mond",
        "Nachtfrosch",
        "Erledige etwas zwischen 22 und 4 Uhr",
        (1,),
        _once(lambda e: e.moment.hour >= 22 or e.moment.hour < 4),
    ),
    # Ab hier geheim: Die App schickt sie erst an die Oberfläche, wenn die Person sie hat. Bitte nicht dokumentieren.
    Achievement(
        "dejavu",
        "Déjà-vu",
        "Dieselbe Aufgabe zweimal an einem Tag erledigt",
        (2,),
        _most(lambda e: (e.task, e.day)),
        True,
    ),
    Achievement(
        "freitag",
        "Schwarzer Kater",
        "An einem Freitag, dem 13., geputzt",
        (1,),
        _once(lambda e: e.day.day == 13 and e.day.weekday() == 4),
        True,
    ),
    Achievement(
        "weihnachten",
        "Weihnachtsfrosch",
        "Zwischen Heiligabend und dem zweiten Feiertag geputzt",
        (1,),
        _once(lambda e: e.day.month == 12 and 24 <= e.day.day <= 26),
        True,
    ),
    Achievement(
        "schalttag",
        "Schaltfrosch",
        "Am 29. Februar geputzt",
        (1,),
        _once(lambda e: (e.day.month, e.day.day) == (2, 29)),
        True,
    ),
    Achievement("winterschlaf", "Winterschlaf", f"Nach {REST} Tagen Pause zurückgekehrt", (1,), _after_a_rest, True),
    Achievement(
        "geisterstunde",
        "Geisterstunde",
        "Zwischen Mitternacht und 1 Uhr geputzt",
        (1,),
        _once(lambda e: e.moment.hour == 0),
        True,
    ),
    Achievement(
        "elite",
        "Elitefrosch",
        "Um genau 13:37 Uhr fertig geworden",
        (1,),
        _once(lambda e: (e.moment.hour, e.moment.minute) == (13, 37)),
        True,
    ),
    Achievement("woche", "Siebentagefrosch", "Eine Woche lang jeden Tag geputzt", (7,), _days_of_a_week, True),
)
FRAMES = ("offen", "bronze", "silber", "gold", "einmalig", "geheim")
PICTURES = (*(f"rahmen-{frame}" for frame in FRAMES), *(achievement.id for achievement in ALL))


def overview(con, person: int, months: list[dict]) -> list[dict]:
    """months sind die abgeschlossenen Monate aus der Auswertung, neueste zuerst."""
    entries = _entries(con, person)
    wins = [_last_day(month["period"]) for month in reversed(months) if person in month["winners"]]
    result = [_progress(achievement, entries, wins) for achievement in ALL]
    return [item for item in result if item["step"] or not item["secret"]]


def earned(before: list[dict], after: list[dict]) -> list[dict]:
    steps = {item["id"]: item["step"] for item in before}
    return [item for item in after if item["step"] > steps.get(item["id"], 0)]


def _progress(achievement: Achievement, entries: list[Entry], wins: list[date]) -> dict:
    limits = achievement.limits
    if achievement.start:
        add = achievement.start()
        values = [(add(entry), entry.day) for entry in entries]
    else:
        values = list(enumerate(wins, 1))
    days = []
    for value, day in values:
        while len(days) < len(limits) and value >= limits[len(days)]:
            days.append(day.isoformat())
    value = values[-1][0] if values else 0
    # Eine Reihe reißt erst, wenn eine ganze Woche leer geblieben ist.
    if achievement.start is _weeks_in_a_row and entries and entries[-1].week < _week(clock.local_day(clock.now())) - 1:
        value = 0
    goal = limits[min(len(days), len(limits) - 1)]
    return {
        "id": achievement.id,
        "title": achievement.title,
        "text": achievement.text.format(goal),
        "step": len(days),
        "steps": len(limits),
        "value": int(value),
        "goal": goal,
        "day": days[-1] if days else None,
        "secret": achievement.secret,
    }


def _entries(con, person: int) -> list[Entry]:
    rows = con.execute(
        "SELECT e.task, e.finished_at, e.duration,"
        " (SELECT COUNT(*) FROM helpers WHERE entry = e.id) AS helpers,"
        " (SELECT MIN(name) FROM places WHERE task = e.task HAVING COUNT(*) = 1) AS place"
        " FROM entries e JOIN helpers h ON h.entry = e.id"
        " WHERE h.person = ? AND e.removed_at IS NULL ORDER BY e.finished_at, e.id",
        (person,),
    )
    return [
        Entry(
            row["task"],
            datetime.fromisoformat(row["finished_at"]).astimezone(),
            row["duration"],
            row["helpers"],
            row["place"],
        )
        for row in rows
    ]


def _week(day: date) -> int:
    return (day.toordinal() - 1) // 7  # Der erste Tag des Kalenders war ein Montag.


def _last_day(month: str) -> date:
    first = date.fromisoformat(f"{month}-01")
    return (first + timedelta(days=31)).replace(day=1) - timedelta(days=1)
