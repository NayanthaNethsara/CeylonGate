"""The trip shape: which Cinnamon hotels the guest sleeps in, and how they move between them.
This is pure planning from the brief; live government checks happen in the planner."""

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Literal

from cg_hotel import catalog
from cg_hotel.trip import TripBrief

STAY_ORDER = ("colombo", "kandy", "yala", "beach")
# Which stop goes first when the nights run short.
DROP_ORDER = ("beach", "kandy", "yala")
EXTRA_NIGHTS = {
    "relaxed": ("beach", "kandy", "yala", "colombo"),
    "balanced": ("kandy", "yala", "beach", "colombo"),
    "packed": ("yala", "kandy", "beach", "colombo"),
}
REGION_LABEL = {
    "colombo": "Colombo",
    "kandy": "Kandy",
    "yala": "Yala",
    "beach": "Beruwala",
}

# The government trains the concierge can book between stays.
TRAIN_ROUTES = {
    ("colombo", "kandy"): ("Colombo Fort", "Kandy", "colombo_fort", "kandy_station"),
    ("kandy", "yala"): ("Kandy", "Ella", "kandy_station", "ella_station"),
}


@dataclass(frozen=True)
class Stay:
    property_id: str
    check_in: date
    nights: int

    @property
    def check_out(self) -> date:
        return self.check_in + timedelta(days=self.nights)


@dataclass(frozen=True)
class Move:
    """Getting from one stay to the next on `day`: a fleet drive, or the train with fleet
    rides to and from the stations."""

    day: date
    origin: str
    destination: str
    by: Literal["train", "drive"]


@dataclass(frozen=True)
class SafariDay:
    day: date
    session: Literal["morning", "afternoon"]


@dataclass
class Route:
    stays: list[Stay]
    moves: list[Move]
    safaris: list[SafariDay]
    arrival: date
    departure: date
    notes: list[str] = field(default_factory=list)


def _stops(brief: TripBrief) -> tuple[list[str], list[str]]:
    wants = set(brief.interests)
    stops = ["colombo"]
    if wants & {"rail", "culture"}:
        stops.append("kandy")
    if "wildlife" in wants:
        stops.append("yala")
    if "beach" in wants:
        stops.append("beach")
    dropped: list[str] = []
    for stop in DROP_ORDER:
        if len(stops) <= brief.nights:
            break
        if stop in stops:
            stops.remove(stop)
            dropped.append(stop)
    return stops, dropped


def _nights(stops: list[str], brief: TripBrief) -> dict[str, int]:
    nights = dict.fromkeys(stops, 1)
    extra = brief.nights - len(stops)
    order = [stop for stop in EXTRA_NIGHTS[brief.pace] if stop in stops]
    if len(stops) > 1 and "colombo" in order:
        order.remove("colombo")
    index = 0
    while extra > 0 and order:
        nights[order[index % len(order)]] += 1
        index += 1
        extra -= 1
    return nights


def build_route(brief: TripBrief) -> Route:
    if brief.arrival_date is None:
        raise ValueError("A route needs an arrival date")
    stops, dropped = _stops(brief)
    nights = _nights(stops, brief)
    stays: list[Stay] = []
    day = brief.arrival_date
    for stop in stops:
        stays.append(Stay(stop, day, nights[stop]))
        day += timedelta(days=nights[stop])
    moves = [
        Move(
            later.check_in,
            earlier.property_id,
            later.property_id,
            "train"
            if brief.trains and (earlier.property_id, later.property_id) in TRAIN_ROUTES
            else "drive",
        )
        for earlier, later in zip(stays, stays[1:], strict=False)
    ]
    safaris: list[SafariDay] = []
    for stay in stays:
        if stay.property_id != "yala":
            continue
        first = stay.check_in + timedelta(days=1)
        if stay.nights >= 2:
            safaris.append(SafariDay(first, brief.safari_session))
            if brief.pace != "relaxed":
                other = "afternoon" if brief.safari_session == "morning" else "morning"
                safaris.append(
                    SafariDay(first if other == "afternoon" else first + timedelta(1), other)
                )
        else:
            # One night: the safari has to fit before the afternoon drive out.
            safaris.append(SafariDay(first, "morning"))
    notes = []
    if dropped:
        names = " and ".join(REGION_LABEL[stop] for stop in dropped)
        notes.append(
            f"{brief.days} days is not quite enough for {names} as well; add a day or two "
            "and I will fit it in."
        )
    return Route(stays, moves, safaris, brief.arrival_date, day, notes)


def drive_label(origin: str, destination: str) -> str:
    minutes = catalog.drive_minutes(origin, destination)
    hours, rest = divmod(minutes, 60)
    if not hours:
        return f"{rest} min"
    return f"{hours} h {rest:02d} min" if rest else f"{hours} h"
