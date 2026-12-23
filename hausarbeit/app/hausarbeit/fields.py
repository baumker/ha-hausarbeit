"""Prüft Eingaben aus der Oberfläche."""

from datetime import datetime, timedelta

from . import clock
from .errors import Rejected

MAX_MINUTES = 24 * 60
MAX_DAYS = 3650


def text(data: dict, key: str, label: str, limit: int, required: bool = False) -> str:
    value = data.get(key, "")
    if not isinstance(value, str):
        raise Rejected(f"{label}: Text erwartet")
    value = value.strip()
    if required and not value:
        raise Rejected(f"{label} fehlt")
    if len(value) > limit:
        raise Rejected(f"{label}: höchstens {limit} Zeichen")
    return value


def whole_number(value, label: str, low: int, high: int) -> int:
    # bool ist in Python auch eine Zahl, hier aber immer ein Fehler.
    if not isinstance(value, int) or isinstance(value, bool) or not low <= value <= high:
        raise Rejected(f"{label}: ganze Zahl von {low} bis {high} erwartet")
    return value


def past_moment(value) -> str:
    try:
        moment = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        raise Rejected("Zeitpunkt ist ungültig") from None
    if moment.tzinfo is None:
        raise Rejected("Zeitpunkt braucht eine Zeitzone")
    if moment.year < 2000:
        raise Rejected("Der Zeitpunkt liegt zu weit zurück")
    # Handy und Server gehen nie ganz gleich.
    if moment > clock.now() + timedelta(minutes=5):
        raise Rejected("Der Zeitpunkt liegt in der Zukunft")
    return clock.to_text(moment)
