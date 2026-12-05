"""Reporting periods in Sri Lanka time, so "today" and "this month" match the officer's calendar."""

from datetime import datetime
from zoneinfo import ZoneInfo

COLOMBO = ZoneInfo("Asia/Colombo")


def today_start() -> datetime:
    return datetime.now(COLOMBO).replace(hour=0, minute=0, second=0, microsecond=0)


def month_start() -> datetime:
    return today_start().replace(day=1)
