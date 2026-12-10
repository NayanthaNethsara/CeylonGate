from datetime import date
from typing import Any

import httpx
import httpx2
import pytest
from cg_hotel import fleet, gateway_client, watcher
from cg_hotel.ride import RideRequest, parse_rules
from fastmcp.utilities.tests import StreamingASGITransport

from tests.system import HOTEL_LOGIN, Gateway, as_supervisor, guest_token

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

    async def call_mcp(
        tool: str, args: dict[str, Any], token: str, consent_id: str | None = None
    ) -> dict[str, Any]:
        if tool == "railways.get_train_schedule":
            return {"train": {"name": "Podi Menike", "origin": "Kandy", "destination": "Ella"}}
        if tool == "railways.search_trains":
            return {"runs": state["runs"]}
        return {"park": args["park"], "blocks": state["blocks"]}

    async def agent_token() -> str:
        return "agent"

    monkeypatch.setattr(gateway_client, "call_mcp", call_mcp)
    monkeypatch.setattr(gateway_client, "agent_token", agent_token)
    monkeypatch.setattr(fleet, "_today", lambda: TODAY)
    fleet.reset_rides()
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
    ride = await fleet.request_ride("Train 1005 on 2026-12-05 from Kandy city", "anna")
    assert ride.status == "scheduled"
    assert ride.pickup_at == "08:10"
    assert ride.train and ride.train.platform == "2"
    assert [item.name for item in ride.trace] == [
        "railways.get_train_schedule",
        "railways.search_trains",
    ]


async def test_delay_event_moves_the_pickup(gateway_state) -> None:
    ride = await fleet.request_ride("Train 1005 on 2026-12-05 from Kandy city", "anna")
    gateway_state["runs"][0]["delay_minutes"] = 40
    gateway_state["runs"][0]["status"] = "delayed"
    updated = await fleet.apply_event(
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
    after = fleet.to_out(fleet.get_ride(ride.ride_id, "anna"))
    assert after.status == "rescheduled" and after.pickup_at == "08:50"
    assert after.changes[-1].message == (
        "Train 1005 is now 40 min late; pickup moved from 08:10 to 08:50."
    )
    assert after.trace[-3].kind == "event"


async def test_events_for_other_trains_or_days_are_ignored(gateway_state) -> None:
    await fleet.request_ride("Train 1005 on 2026-12-05", "anna")
    other_train = {"service": "railways", "target": "1047", "from": "2026-12-05", "to": "None"}
    other_day = {"service": "railways", "target": "1005", "from": "2026-12-06", "to": "2026-12-07"}
    for data in (other_train, other_day):
        assert await fleet.apply_event({"type": "state.changed", "data": data}) == []


async def test_cancelled_train_moves_to_the_next_running_train(gateway_state) -> None:
    gateway_state["runs"][0].update(status="cancelled", cancel_reason="Landslide")
    ride = await fleet.request_ride("Train 1005 on 2026-12-05 from Kandy city", "anna")
    assert ride.train and ride.train.train_no == "1015"
    assert ride.pickup_at == "10:35"
    assert ride.note == (
        "Train 1005 Podi Menike is cancelled on 2026-12-05 (Landslide), so the pickup now "
        "matches the 11:10 Udarata Menike."
    )


async def test_closed_block_moves_the_safari_drop_off(gateway_state) -> None:
    gateway_state["blocks"][0] = _block(1, "closed", "Flooded track")
    ride = await fleet.request_ride(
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
    ride = await fleet.request_ride("Yala safari on 2026-12-06", "anna")
    assert ride.status == "cancelled" and ride.pickup_at is None


def test_rides_belong_to_their_rider(gateway_state) -> None:
    ride = fleet.Ride(
        ride_id="ride_1",
        user_id="anna",
        request=RideRequest(ride_date=DAY),
        pickup="Kandy",
        drive_minutes=15,
        plan=fleet.Plan(True, "08:10", "Kandy railway station"),
    )
    fleet._rides[ride.ride_id] = ride
    with pytest.raises(fleet.HotelError):
        fleet.get_ride("ride_1", "someone-else")


def test_sse_frames_parse_into_events() -> None:
    event_id, event = gateway_client.parse_sse(
        ["id: 7", "event: state.changed", 'data: {"type": "state.changed", "data": {}}']
    )
    assert event_id == "7" and event == {"type": "state.changed", "data": {}}


def test_live_feed_keeps_government_changes_only() -> None:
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


async def test_fleet_ride_follows_a_government_train_delay(gateway: Gateway) -> None:
    from cg_gateway.main import app as gateway_app
    from cg_gateway.main import mcp_app
    from cg_hotel.main import app as hotel_app

    fleet.reset_rides()

    def mcp_factory(headers=None, timeout=None, auth=None, **kwargs) -> httpx2.AsyncClient:
        return httpx2.AsyncClient(
            transport=StreamingASGITransport(gateway_app),
            base_url="http://gw",
            headers=headers,
            timeout=timeout,
            auth=auth,
            **kwargs,
        )

    gateway_client.use_gateway_transport(
        httpx.ASGITransport(app=gateway_app), mcp_client_factory=mcp_factory
    )
    try:
        admin = await gateway.staff("a.rajapaksha@ceylongate.gov.lk")
        approve_partner = await gateway.portal.post(
            "/admin/applications/app_cinnamon/approve",
            headers=admin,
            json={
                "scopes": [
                    "railways:read",
                    "railways:book",
                    "wildlife:read",
                    "wildlife:book",
                    "immigration:eta.submit",
                    "wildlife:group.request",
                ],
                "rate_limit_per_min": 60,
            },
        )
        assert approve_partner.status_code == 200

        async with (
            mcp_app.lifespan(mcp_app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=hotel_app), base_url="http://hotel"
            ) as hotel_api,
        ):
            refused = await hotel_api.post(
                "/api/fleet/rides",
                json={"message": "Train 1005"},
                headers={"Authorization": f"Bearer {guest_token()}"},
            )
            assert refused.status_code == 401

            login = await hotel_api.post("/api/concierge/demo-login", json=HOTEL_LOGIN)
            guest = {"Authorization": f"Bearer {login.json()['access_token']}"}
            booked = await hotel_api.post(
                "/api/fleet/rides",
                headers=guest,
                json={"message": "Drop me for train 1005 on 2026-12-05 from Kandy city"},
            )
            assert booked.status_code == 200, booked.text
            ride = booked.json()
            assert ride["status"] == "scheduled" and ride["pickup_at"] == "08:10"

            delayed = await gateway.internal(
                "POST",
                "/internal/state-changes",
                json={
                    "service": "railways",
                    "action": "delay_run",
                    "target": "1005",
                    "from_date": "2026-12-05",
                    "to_date": "2026-12-05",
                    "delay_minutes": 30,
                    "reason": "Signal fault",
                },
                actor=as_supervisor(),
            )
            assert delayed.status_code == 200, delayed.text
            await fleet.apply_event(
                {
                    "type": "state.changed",
                    "data": {
                        "service": "railways",
                        "action": "delay_run",
                        "target": "1005",
                        "from": "2026-12-05",
                        "to": "2026-12-05",
                        "reason": "Signal fault",
                    },
                }
            )

            after = (
                await hotel_api.get(f"/api/fleet/rides/{ride['ride_id']}", headers=guest)
            ).json()
            assert after["status"] == "rescheduled"
            assert after["pickup_at"] == "08:40"
            assert after["train"]["delay_minutes"] == 30
    finally:
        gateway_client.use_gateway_transport(None)
