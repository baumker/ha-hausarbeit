"""Zeit: gespeichert wird in UTC, Fälligkeiten rechnen mit Kalendertagen am Wohnort."""

from datetime import UTC, date, datetime


def now() -> datetime:
    return datetime.now(UTC)


def to_text(moment: datetime) -> str:
    """Einheitliche UTC-Schreibweise, damit die Datenbank Zeitpunkte als Text sortieren kann."""
    return moment.astimezone(UTC).isoformat(timespec="seconds")


def local_day(moment: datetime) -> date:
    """Kalendertag in der Zeitzone, die Home Assistant der App vorgibt."""
    return moment.astimezone().date()
