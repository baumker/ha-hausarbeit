"""Feste Termine: bestimmte Wochentage oder ein Tag im Monat."""

from calendar import monthrange
from datetime import date, timedelta
from typing import NamedTuple

DAY = timedelta(days=1)


class Schedule(NamedTuple):
    every: int  # alle so viele Wochen oder Monate
    weekdays: tuple[int, ...]  # 0 ist Montag, leer heißt monatlich
    month_day: int | None  # in kürzeren Monaten gilt der letzte Tag
    start: date  # legt fest, welche Wochen oder Monate an der Reihe sind

    def after(self, day: date) -> date:
        """Erster Termin nach diesem Tag."""
        turn = self._turn(day)
        return next(found for found in self._dates(turn) + self._dates(turn + 1) if found > day)

    def until(self, day: date) -> date:
        """Letzter Termin bis zu diesem Tag, ihn eingeschlossen."""
        turn = self._turn(day)
        return next(found for found in reversed(self._dates(turn - 1) + self._dates(turn)) if found <= day)

    def _turn(self, day: date) -> int:
        if self.weekdays:
            return (_monday(day) - _monday(self.start)).days // (7 * self.every)
        return (_month(day) - _month(self.start)) // self.every

    def _dates(self, turn: int) -> list[date]:
        if self.weekdays:
            monday = _monday(self.start) + timedelta(weeks=turn * self.every)
            return [monday + timedelta(days=weekday) for weekday in self.weekdays]
        year, month = divmod(_month(self.start) + turn * self.every, 12)
        return [date(year, month + 1, min(self.month_day, monthrange(year, month + 1)[1]))]


def _monday(day: date) -> date:
    return day - timedelta(days=day.weekday())


def _month(day: date) -> int:
    return day.year * 12 + day.month - 1
