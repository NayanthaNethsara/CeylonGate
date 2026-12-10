from datetime import date

from cg_hotel.itinerary import build_route
from cg_hotel.planner import choose_run, choose_slot
from cg_hotel.trip import TripBrief, parse_rules

TODAY = date(2026, 11, 28)


def _slot(block: str, session: str = "morning", free: int = 5) -> dict:
    return {
        "slot_id": f"{block}-2026-12-01-{session}",
        "block_id": block,
        "session": session,
        "available_for_you": free,
    }


def _run(train_no: str, name: str, depart: str, free: int) -> dict:
    return {
        "run_id": f"{train_no}-2026-11-30-first",
        "train_no": train_no,
        "name": name,
        "depart_time": depart,
        "available_for_you": free,
    }


def test_rules_read_party_dates_and_preferences() -> None:
    update = parse_rules(
        "A 4-day trip for 2 people from 3 December, second class, afternoon safari in block 3",
        TODAY,
    )
    assert update.pax == 2
    assert update.days == 4
    assert update.arrival_date == date(2026, 12, 3)
    assert update.travel_class == "second"
    assert update.safari_session == "afternoon"
    assert update.preferred_block == 3


def test_rules_resolve_relative_dates_without_reading_them_as_trip_length() -> None:
    update = parse_rules("Arriving in 3 days, no safari please", TODAY)
    assert update.arrival_date == date(2026, 12, 1)
    assert update.days is None
    assert update.include_safari is False


def test_follow_up_keeps_earlier_choices() -> None:
    first = TripBrief(pax=3, arrival_date=TODAY).merged(parse_rules("second class train", TODAY))
    second = first.merged(parse_rules("make it 2 people", TODAY))
    assert second.travel_class == "second" and second.pax == 2


def test_closed_block_moves_to_next_preferred_block_with_reason() -> None:
    request = TripBrief(pax=3, arrival_date=TODAY)
    slots = [_slot("yala-b1"), _slot("yala-b2"), _slot("yala-b5")]
    chosen, note = choose_slot(slots, {"yala-b1": {"reason": "flooding"}}, request)
    assert chosen["block_id"] == "yala-b5"
    assert note and "Block 1 is closed (flooding)" in note


def test_full_session_falls_back_to_other_session() -> None:
    request = TripBrief(pax=3, arrival_date=TODAY, preferred_block=2)
    slots = [_slot("yala-b2", "morning", free=0), _slot("yala-b2", "afternoon")]
    chosen, note = choose_slot(slots, {}, request)
    assert chosen["session"] == "afternoon"
    assert note and "morning safari is full" in note


def test_preferred_slot_has_no_note() -> None:
    chosen, note = choose_slot([_slot("yala-b1")], {}, TripBrief(pax=3, arrival_date=TODAY))
    assert chosen["block_id"] == "yala-b1" and note is None


def test_train_skips_early_departure_and_full_trains() -> None:
    runs = [
        _run("1045", "Ella Odyssey", "06:10:00", 40),
        _run("1005", "Podi Menike", "08:45:00", 1),
        _run("1015", "Udarata Menike", "11:10:00", 20),
    ]
    chosen, note = choose_run(runs, TripBrief(pax=3, arrival_date=TODAY))
    assert chosen["train_no"] == "1015"
    assert note and "08:45 Podi Menike" in note


def test_no_seats_anywhere_returns_none() -> None:
    chosen, _ = choose_run(
        [_run("1005", "Podi Menike", "08:45:00", 0)], TripBrief(pax=3, arrival_date=TODAY)
    )
    assert chosen is None


def test_cancelled_train_is_skipped_with_reason() -> None:
    cancelled = {**_run("1005", "Podi Menike", "08:45:00", 0), "status": "cancelled"}
    runs = [cancelled, _run("1015", "Udarata Menike", "11:10:00", 20)]
    chosen, note = choose_run(runs, TripBrief(pax=3, arrival_date=TODAY))
    assert chosen["train_no"] == "1015"
    assert note and "Podi Menike is cancelled" in note


def test_rules_read_party_interests_and_intent() -> None:
    assert parse_rules("Just me", TODAY).pax == 1
    assert parse_rules("All three of us", TODAY).pax == 3
    everything = parse_rules("A bit of everything", TODAY)
    assert everything.interests == ["wildlife", "rail", "culture", "beach"]
    assert parse_rules("Looks good, hold it", TODAY).intent == "confirm"
    assert parse_rules("Let's start over", TODAY).intent == "reset"
    assert parse_rules("Landing 13 Dec, 7 days", TODAY).days == 7


def test_route_visits_each_region_once_in_order() -> None:
    brief = TripBrief(
        arrival_date=date(2026, 12, 13),
        days=7,
        pax=3,
        interests=("wildlife", "rail", "culture", "beach"),
    )
    route = build_route(brief)
    assert [stay.property_id for stay in route.stays] == ["colombo", "kandy", "yala", "beach"]
    assert sum(stay.nights for stay in route.stays) == 6
    assert [move.by for move in route.moves] == ["train", "train", "drive"]
    assert route.safaris and route.departure == date(2026, 12, 19)


def test_short_trip_drops_the_beach_first_and_says_so() -> None:
    brief = TripBrief(
        arrival_date=date(2026, 12, 13),
        days=3,
        pax=2,
        interests=("wildlife", "beach"),
    )
    route = build_route(brief)
    assert [stay.property_id for stay in route.stays] == ["colombo", "yala"]
    assert route.notes and "Beruwala" in route.notes[0]


def test_no_trains_means_the_fleet_drives() -> None:
    brief = TripBrief(
        arrival_date=date(2026, 12, 13),
        days=5,
        pax=2,
        interests=("culture", "wildlife"),
    ).merged(parse_rules("no trains please", TODAY))
    assert brief.trains is False
    assert {move.by for move in build_route(brief).moves} == {"drive"}
