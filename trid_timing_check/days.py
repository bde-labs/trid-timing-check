from datetime import date, timedelta
from typing import Dict, List

from .model import FIRST_DAY, LAST_DAY, Calendar, InputError, shown


def nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    first = date(year, month, 1)
    return first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))


def last_weekday(year: int, month: int, weekday: int) -> date:
    last = date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - weekday) % 7)


def holidays(year: int) -> List[date]:
    """The 11 legal public holidays of 5 U.S.C. 6103(a) on their actual dates (observed weekdays are not holidays here)."""
    return [date(year, 1, 1), nth_weekday(year, 1, 0, 3), nth_weekday(year, 2, 0, 3), last_weekday(year, 5, 0), date(year, 6, 19), date(year, 7, 4),
            nth_weekday(year, 9, 0, 1), nth_weekday(year, 10, 0, 2), date(year, 11, 11), nth_weekday(year, 11, 3, 4), date(year, 12, 25)]


def is_specific(day: date, cache: Dict[int, List[date]]) -> bool:
    """A specific business day (12 CFR 1026.2(a)(6)): every day but Sundays and the holidays. Saturdays count."""
    if day.weekday() == 6:
        return False
    if day.year not in cache:
        cache[day.year] = holidays(day.year)
    return day not in cache[day.year]


def is_general(day: date, calendar: Calendar) -> bool:
    """A general business day: a weekday the creditor is open and not one of its closed dates."""
    return day.weekday() in calendar.open_weekdays and day not in calendar.closed


def add_days(start: date, count: int, specific: bool, calendar: Calendar) -> date:
    """The count-th business day after start (start itself is not counted)."""
    cache: Dict[int, List[date]] = {}
    day, found = start, 0
    while found < count:
        day += timedelta(days=1)
        if day > LAST_DAY:
            raise InputError("a business day after %s falls after %s" % (shown(start), LAST_DAY.isoformat()))
        if is_specific(day, cache) if specific else is_general(day, calendar):
            found += 1
    return day
