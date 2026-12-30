import calendar as stdlib_calendar
from collections import defaultdict
from datetime import date
from typing import Any

from fitvelo.storage import StoredRide


def month_calendar(year: int, month: int, rides: list[StoredRide]) -> list[list[dict[str, Any]]]:
    rides_by_date: dict[date, list[StoredRide]] = defaultdict(list)
    for ride in rides:
        rides_by_date[date.fromisoformat(ride.ride_date)].append(ride)

    weeks = stdlib_calendar.Calendar(firstweekday=0).monthdatescalendar(year, month)
    return [
        [
            {
                "date": day,
                "in_month": day.month == month,
                "rides": rides_by_date.get(day, []),
            }
            for day in week
        ]
        for week in weeks
    ]
