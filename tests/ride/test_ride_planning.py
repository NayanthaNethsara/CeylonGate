from datetime import date
from typing import Any

import pytest
from cg_ride import gateway_client, planner
from cg_ride.ride import RideRequest, parse_rules

TODAY = date(2026, 11, 26)
DAY = date(2026, 12, 5)


def _run(train_no: str, name: str, depart: str, **changes: Any) -> dict[str, Any]:
    return {
        "run_id": f"{train_no}-2026-12-05-second",
        "train_no": train_no,
        "name": name,
        "origin": "Kandy",
        "depart_time": depart,
        "status": "running",
        "delay_minutes": 0,
        "platform": "2",
        "cancel_reason": None,
        **changes,
    }


def _block(number: int, status: str = "open", reason: str | None = None) -> dict[str, Any]:
    return {
        "block_id": f"yala-b{number}",
        "name": f"Block {number}",
        "status": status,
        "reason": reason,
    }


@pytest.fixture
def gateway_state(monkeypatch) -> dict[str, Any]:
    state: dict[str, Any] = {
        "runs": [
            _run("1005", "Podi Menike", "08:45:00"),
            _run("1015", "Udarata Menike", "11:10:00"),
        ],
        "blocks": [_block(1), _block(2), _block(5)],
    }

    async def call_mcp(tool: str, args: dict[str, Any], token: str) -> dict[str, Any]:
        if tool == "railways.get_train_schedule":
            return {"train": {"name": "Podi Menike", "origin": "Kandy", "destination": "Ella"}}
        if tool == "railways.search_trains":
            return {"runs": state["runs"]}
        if tool == "railways.book_seats":
            state["booked"] = args["run_id"]
            raise gateway_client.GatewayRefusal("SCOPE_MISSING", "needs railways:book")
        return {"park": args["park"], "blocks": state["blocks"]}

    async def agent_token() -> str:
        return "agent"

    monkeypatch.setattr(gateway_client, "call_mcp", call_mcp)
    monkeypatch.setattr(gateway_client, "agent_token", agent_token)
    monkeypatch.setattr(planner, "_today", lambda: TODAY)
    planner.reset_rides()
    return state


def test_rules_read_station_and_safari_requests() -> None:
    station = parse_rules("Drop me at Kandy station for train 1005 tomorrow from Kandy city", TODAY)
    assert station.kind == "station" and station.train_no == "1005"
    assert station.ride_date == date(2026, 11, 27) and station.pickup == "Kandy city"

    safari = parse_rules("Yala block 1 afternoon safari on 2026-12-06 for 3 people", TODAY)
    assert safari.kind == "safari" and safari.park == "yala" and safari.block == 1
    assert safari.session == "afternoon" and safari.riders == 3
    assert safari.train_no is None


async def test_station_pickup_leaves_time_to_drive_and_board(gateway_state) -> None:
    ride = await planner.request_ride("Train 1005 on 2026-12-05 from Kandy city", "anna")
    assert ride.status == "scheduled"
    assert ride.pickup_at == "08:10"
    assert ride.train and ride.train.platform == "2"
    assert [item.name for item in ride.trace] == [
        "railways.get_train_schedule",
        "railways.search_trains",
    ]


async def test_delay_event_moves_the_pickup(gateway_state) -> None:
    ride = await planner.request_ride("Train 1005 on 2026-12-05 from Kandy city", "anna")
    gateway_state["runs"][0]["delay_minutes"] = 40
    gateway_state["runs"][0]["status"] = "delayed"
    updated = await planner.apply_event(
        {
            "type": "state.changed",
            "data": {
                "service": "railways",
                "action": "delay_run",
                "target": "1005",
                "from": "2026-12-05",
                "to": "2026-12-05",
            },
        }
    )
    assert updated == [ride.ride_id]
    after = planner.to_out(planner.get_ride(ride.ride_id, "anna"))
    assert after.status == "rescheduled" and after.pickup_at == "08:50"
    assert after.changes[-1].message == (
        "Train 1005 is now 40 min late; pickup moved from 08:10 to 08:50."
    )
    assert after.trace[-3].kind == "event"


async def test_events_for_other_trains_or_days_are_ignored(gateway_state) -> None:
    await planner.request_ride("Train 1005 on 2026-12-05", "anna")
    other_train = {"service": "railways", "target": "1047", "from": "2026-12-05", "to": "None"}
    other_day = {"service": "railways", "target": "1005", "from": "2026-12-06", "to": "2026-12-07"}
    for data in (other_train, other_day):
        assert await planner.apply_event({"type": "state.changed", "data": data}) == []


async def test_cancelled_train_moves_to_the_next_running_train(gateway_state) -> None:
    gateway_state["runs"][0].update(status="cancelled", cancel_reason="Landslide")
    ride = await planner.request_ride("Train 1005 on 2026-12-05 from Kandy city", "anna")
    assert ride.train and ride.train.train_no == "1015"
    assert ride.pickup_at == "10:35"
    assert ride.note == (
        "Train 1005 Podi Menike is cancelled on 2026-12-05 (Landslide), so the pickup now "
        "matches the 11:10 Udarata Menike."
    )


async def test_closed_block_moves_the_safari_drop_off(gateway_state) -> None:
    gateway_state["blocks"][0] = _block(1, "closed", "Flooded track")
    ride = await planner.request_ride(
        "Yala block 1 morning safari on 2026-12-06 from Tissamaharama", "anna"
    )
    assert ride.park and ride.park.block_id == "yala-b2"
    assert ride.pickup_at == "05:10"
    assert ride.note == (
        "Yala Block 1 is closed on 2026-12-06 (Flooded track), so the drop-off is set for "
        "Block 2 instead."
    )


async def test_every_block_closed_cancels_the_ride(gateway_state) -> None:
    gateway_state["blocks"] = [_block(1, "closed"), _block(2, "closed")]
    ride = await planner.request_ride("Yala safari on 2026-12-06", "anna")
    assert ride.status == "cancelled" and ride.pickup_at is None


async def test_booking_attempt_is_refused_and_traced(gateway_state) -> None:
    ride = await planner.request_ride("Train 1005 on 2026-12-05 from Kandy city", "anna")
    attempt = await planner.try_booking(planner.get_ride(ride.ride_id, "anna"))
    assert attempt.refused and attempt.code == "SCOPE_MISSING"
    assert gateway_state["booked"] == "1005-2026-12-05-second"
    last = attempt.ride.trace[-1]
    assert last.kind == "refused" and last.name == "railways.book_seats"


def test_rides_belong_to_their_rider(gateway_state) -> None:
    ride = planner.Ride(
        ride_id="ride_1",
        user_id="anna",
        request=RideRequest(ride_date=DAY),
        pickup="Kandy",
        drive_minutes=15,
        plan=planner.Plan(True, "08:10", "Kandy railway station"),
    )
    planner._rides[ride.ride_id] = ride
    with pytest.raises(planner.RideError):
        planner.get_ride("ride_1", "someone-else")


def test_sse_frames_parse_into_events() -> None:
    event_id, event = gateway_client.parse_sse(
        ["id: 7", "event: state.changed", 'data: {"type": "state.changed", "data": {}}']
    )
    assert event_id == "7" and event == {"type": "state.changed", "data": {}}


async def test_hotel_books_an_uber_transfer_with_its_partner_key(
    gateway_state, monkeypatch
) -> None:
    import httpx
    from cg_hotel import uber
    from cg_hotel.config import get_settings as hotel_settings
    from cg_hotel.errors import HotelError
    from cg_ride.main import app as ride_app

    monkeypatch.setattr(hotel_settings(), "uber_url", "http://uber")
    uber.use_uber_transport(httpx.ASGITransport(app=ride_app))
    try:
        message = uber.transfer_request("1005-2026-12-05-second", 4)
        assert message.startswith("Drop us at Kandy station for train 1005 on 2026-12-05")
        ride = await uber.book_transfer("1005-2026-12-05-second", 4, "anna")
        assert ride["pickup_at"] == "08:05" and ride["riders"] == 4
        assert ride["pickup"] == "Cinnamon Citadel" and ride["booked_by"] == "cinnamon-life"
        assert [mine.ride_id for mine in planner.list_rides("anna")] == [ride["ride_id"]]
        with pytest.raises(planner.RideError, match="Not your ride"):
            planner.get_ride(ride["ride_id"], "someone-else")
        assert (await uber.read_transfer(ride["ride_id"]))["status"] == "scheduled"

        monkeypatch.setattr(hotel_settings(), "uber_partner_key", "wrong")
        with pytest.raises(HotelError, match="X-Partner-Key"):
            await uber.read_transfer(ride["ride_id"])
    finally:
        uber.use_uber_transport(None)


def test_live_feed_keeps_government_changes_only() -> None:
    from cg_ride import watcher

    watcher.state.recent.clear()
    watcher.remember("1", {"type": "meter.recorded", "data": {"action": "x"}}, [])
    watcher.remember(
        "2",
        {"type": "state.changed", "data": {"service": "railways", "target": 1005, "reason": "Fog"}},
        ["ride_1"],
    )
    assert [event["id"] for event in watcher.state.recent] == ["2"]
    assert watcher.state.recent[0]["target"] == "1005"
    watcher.state.recent.clear()
