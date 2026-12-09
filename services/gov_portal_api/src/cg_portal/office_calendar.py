"""Working days of a government office: Monday to Friday, except public holidays.

Timers that wait on officers count working days, so a case sent on Friday evening is not late
on Monday morning. Holidays are listed per year. The 2026 list was taken from
officeholidays.com (December 2026); check it against the gazette of public holidays
(documents.gov.lk) and add each new year before it starts. A year with no list counts only
weekends.
"""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

COLOMBO = ZoneInfo("Asia/Colombo")

HOLIDAYS: dict[int, dict[date, str]] = {
    2026: {
        date(2026, 1, 3): "Duruthu Full Moon Poya",
        date(2026, 1, 15): "Tamil Thai Pongal Day",
        date(2026, 2, 1): "Navam Full Moon Poya",
        date(2026, 2, 4): "National Day",
        date(2026, 2, 15): "Mahasivarathri Day",
        date(2026, 3, 2): "Madin Full Moon Poya",
        date(2026, 3, 18): "Public institutions holiday",
        date(2026, 3, 21): "Id-Ul-Fitr",
        date(2026, 3, 25): "Public institutions holiday",
        date(2026, 4, 1): "Bak Full Moon Poya",
        date(2026, 4, 3): "Good Friday",
        date(2026, 4, 8): "Public institutions holiday",
        date(2026, 4, 13): "Sinhala and Tamil New Year Eve",
        date(2026, 4, 14): "Sinhala and Tamil New Year",
        date(2026, 4, 15): "Public institutions holiday",
        date(2026, 5, 1): "Labour Day",
        date(2026, 5, 28): "Id-Ul-Adha",
        date(2026, 5, 30): "Vesak Full Moon Poya",
        date(2026, 5, 31): "Day after Vesak Full Moon Poya",
        date(2026, 6, 29): "Poson Full Moon Poya",
        date(2026, 7, 29): "Esala Full Moon Poya",
        date(2026, 8, 26): "Milad-Un-Nabi",
        date(2026, 8, 27): "Nikini Full Moon Poya",
        date(2026, 9, 26): "Binara Full Moon Poya",
        date(2026, 10, 25): "Vap Full Moon Poya",
        date(2026, 11, 8): "Deepavali",
        date(2026, 11, 24): "Il Full Moon Poya",
        date(2026, 12, 23): "Unduvap Full Moon Poya",
        date(2026, 12, 25): "Christmas Day",
    },
}


def is_working_day(day: date) -> bool:
    return day.weekday() < 5 and day not in HOLIDAYS.get(day.year, {})


def working_days_between(start: datetime, end: datetime) -> int:
    """Whole working days from `start` to `end`, in Colombo: the day it started does not count,
    the day it is now does once it is over. Something sent on Friday is one working day old
    at the end of Monday."""
    first = start.astimezone(COLOMBO).date()
    last = end.astimezone(COLOMBO).date()
    days = 0
    day = first + timedelta(days=1)
    while day < last:
        days += is_working_day(day)
        day += timedelta(days=1)
    return days
