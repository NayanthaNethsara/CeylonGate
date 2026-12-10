import json
from datetime import date, timedelta

import httpx
import httpx2
from cg_common.signing import canonical_body, detached_signature
from fastmcp.utilities.tests import StreamingASGITransport

from tests.system import HOTEL_LOGIN, Gateway


async def test_webhook_and_a2a_signature_verification(gateway: Gateway) -> None:
    from cg_gateway.main import app as gateway_app
    from cg_hotel import fleet, rooms
    from cg_hotel.main import app as hotel_app
    from cg_hotel.planner import reset_sessions
    from cg_hotel.signing import use_jwks_transport

    reset_sessions()
    rooms.reset_rooms()
    fleet.reset_rides()
    use_jwks_transport(httpx.ASGITransport(app=gateway_app))
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=hotel_app), base_url="http://hotel"
        ) as hotel:
            card = await hotel.get("/.well-known/agent-card.json")
            assert card.status_code == 200
            assert card.json()["skills"][0]["id"] == "answer_government_query"

            payload = canonical_body({"type": "task.updated", "data": {"task_id": "t1"}})
            missing = await hotel.post("/webhooks/ceylongate", content=payload)
            assert missing.status_code == 401

            tampered = await hotel.post(
                "/webhooks/ceylongate",
                content=b'{"type":"tampered"}',
                headers={"X-CG-Signature": detached_signature(payload)},
            )
            assert tampered.status_code == 401

            valid = await hotel.post(
                "/webhooks/ceylongate",
                content=payload,
                headers={"X-CG-Signature": detached_signature(payload)},
            )
            assert valid.status_code == 200 and valid.json()["received"] is True

            held = rooms.hold_rooms("Anna Müller", "2026-12-01", "2026-12-06", 3)
            rpc = canonical_body(
                {
                    "jsonrpc": "2.0",
                    "id": "1",
                    "method": "SendMessage",
                    "params": {
                        "message": {
                            "parts": [
                                {
                                    "data": {
                                        "request": "proof_of_accommodation",
                                        "booking_ref": held.booking_ref,
                                    }
                                }
                            ]
                        }
                    },
                }
            )
            a2a_res = await hotel.post(
                "/a2a",
                content=rpc,
                headers={"X-CG-Signature": detached_signature(rpc)},
            )
            assert a2a_res.status_code == 200
            data = a2a_res.json()["result"]["parts"][0]["data"]
            assert data["booking_ref"] == held.booking_ref
            assert data["guest_count"] == 3
    finally:
        use_jwks_transport(None)


async def test_hotel_agent_end_to_end_flow(gateway: Gateway) -> None:
    from cg_gateway.main import app as gateway_app
    from cg_gateway.main import mcp_app
    from cg_hotel import fleet, gateway_client, planner, rooms
    from cg_hotel.main import app as hotel_app
    from cg_hotel.signing import use_jwks_transport

    planner.reset_sessions()
    rooms.reset_rooms()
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

    use_jwks_transport(httpx.ASGITransport(app=gateway_app))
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

        warden = await gateway.staff("k.perera@wildlife.gov.lk")
        draft = (
            await gateway.portal.post(
                "/command-box/interpret",
                headers=warden,
                json={"text": "Close Yala Block 1 for 21 days due to flooding; keep Block 5 open."},
            )
        ).json()
        confirmed = await gateway.portal.post(
            f"/command-box/{draft['id']}/confirm", headers=warden, json={}
        )
        assert confirmed.status_code == 200

        async with (
            mcp_app.lifespan(mcp_app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=hotel_app), base_url="http://hotel"
            ) as hotel,
        ):
            login = await hotel.post("/api/concierge/demo-login", json=HOTEL_LOGIN)
            assert login.status_code == 200
            guest_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

            arrival = (date.today() + timedelta(days=1)).isoformat()
            chat = await hotel.post(
                "/api/concierge/chat",
                headers=guest_headers,
                json={
                    "message": (
                        f"Plan a 5-day trip from {arrival} for 3 people: the Kandy-Ella "
                        "train, a Yala safari and some beach."
                    )
                },
            )
            assert chat.status_code == 200, chat.text
            trip = chat.json()
            assert trip["stage"] == "proposed", trip["reply"]
            legs = [leg for day in trip["itinerary"] for leg in day["legs"]]
            wildlife_leg = next(leg for leg in legs if leg["source"] == "wildlife")
            assert wildlife_leg["title"].endswith("Block 5")
            assert wildlife_leg["note"] and "Block 1" in wildlife_leg["note"]
            assert {leg["source"] for leg in legs} == {
                "hotel",
                "railways",
                "wildlife",
                "fleet",
                "immigration",
            }
            session_id = trip["session_id"]

            held = await hotel.post(
                f"/api/concierge/sessions/{session_id}/hold", headers=guest_headers
            )
            assert held.status_code == 200, held.text
            consent_req_id = held.json()["consent"]["request_id"]

            approved_consent = await gateway.client.post(
                f"/consents/requests/{consent_req_id}/approve",
                headers=await gateway.staff("anna@example.de"),
            )
            assert approved_consent.status_code == 200, approved_consent.text

            executed = await hotel.post(
                f"/api/concierge/sessions/{session_id}/execute",
                headers=guest_headers,
            )
            assert executed.status_code == 200, executed.text
            await planner.wait_for_booking(session_id)
            done = (
                await hotel.get(f"/api/concierge/sessions/{session_id}", headers=guest_headers)
            ).json()
            assert done["stage"] == "booked", done["messages"][-1]
            assert {b["source"] for b in done["bookings"]} == {
                "hotel",
                "railways",
                "wildlife",
                "fleet",
            }
            fleet_rides = (await hotel.get("/api/fleet/rides", headers=guest_headers)).json()
            assert len(fleet_rides) >= 6
            assert all(ride["booked_by"] == "concierge" for ride in fleet_rides)
            assert {ride["status"] for ride in fleet_rides} <= {"planned", "scheduled"}
            assert len(done["tasks"]) == 1
            task_id = done["tasks"][0]["task_id"]
            assert done["tasks"][0]["state"] == "working"
            assert any(step["name"] == "proof_of_accommodation" for step in done["tool_trace"])

            officer = await gateway.staff("r.jayasinghe@immigration.gov.lk")
            cases = (
                await gateway.portal.get("/workbench/cases?state=awaiting_officer", headers=officer)
            ).json()
            case = next(row for row in cases if row["a2a_task_id"] == task_id)
            decided = await gateway.portal.post(
                f"/workbench/cases/{case['id']}/decision",
                headers=officer,
                json={"decision": "approve", "note": "Spelling variant of the same name"},
            )
            assert decided.status_code == 200

            push_body = json.dumps(
                {
                    "type": "task.updated",
                    "data": {
                        "task_id": task_id,
                        "state": "completed",
                        "status_message": "Decision made. Signed outcome attached.",
                    },
                },
                sort_keys=True,
                separators=(",", ":"),
            ).encode()
            webhook = await hotel.post(
                "/webhooks/ceylongate",
                content=push_body,
                headers={"X-CG-Signature": detached_signature(push_body)},
            )
            assert webhook.status_code == 200 and webhook.json()["updated"] is True

            # The webhook alone brings the officer's decision back: the hotel fetches the
            # signed outcome with its own agent token and tells the guest in the chat.
            after = (
                await hotel.get(f"/api/concierge/sessions/{session_id}", headers=guest_headers)
            ).json()
            task = after["tasks"][0]
            assert task["state"] == "completed"
            assert len(task["travellers"]) == 3
            assert all(t["status"] == "approved" and t["verified"] for t in task["travellers"])
            news = after["messages"][-1]
            assert news["kind"] == "update" and news["source"] == "Department of Immigration"
    finally:
        gateway_client.use_gateway_transport(None)
        use_jwks_transport(None)


async def test_hotel_marks_a_closed_safari_and_asks_for_the_refund(
    gateway: Gateway, monkeypatch
) -> None:
    from cg_gateway.main import app as gateway_app
    from cg_hotel import gateway_client, planner
    from cg_hotel.main import app as hotel_app
    from cg_hotel.signing import use_jwks_transport

    planner.reset_sessions()
    trip = planner.get_or_create_session(None, "anna.mueller")
    trip.bookings.append(
        planner.BookingRecord(source="wildlife", reference="WLP-77", summary="Yala safari")
    )
    calls: list[tuple[str, dict]] = []

    async def fake_call(tool: str, args: dict, _token: str, consent_id=None) -> dict:
        calls.append((tool, args))
        return {"refund_id": "rfd_77", "permit_no": args["permit_no"], "status": "pending"}

    async def fake_agent_token() -> str:
        return "agent-token"

    monkeypatch.setattr(gateway_client, "call_mcp", fake_call)
    monkeypatch.setattr(gateway_client, "agent_token", fake_agent_token)

    async def push(event: dict) -> dict:
        body = canonical_body(event)
        response = await hotel.post(
            "/webhooks/ceylongate",
            content=body,
            headers={"X-CG-Signature": detached_signature(body)},
        )
        assert response.status_code == 200, response.text
        return response.json()

    use_jwks_transport(httpx.ASGITransport(app=gateway_app))
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=hotel_app), base_url="http://hotel"
        ) as hotel:
            # A refund before any closure is refused.
            try:
                await planner.request_closure_refund(trip, "WLP-77")
                raise AssertionError("refund allowed before a closure")
            except planner.HotelError as error:
                assert error.code == "CONFLICT"

            closure = {
                "type": "booking.disrupted",
                "data": {
                    "service": "wildlife",
                    "action": "close_block",
                    "ref": "WLP-77",
                    "service_date": "2026-12-06",
                    "reason": "Flooded track",
                },
            }
            closed = await push(closure)
            assert closed["updated"] is True
            assert trip.bookings[0].status == "disrupted"
            assert "Flooded track" in (trip.bookings[0].notice or "")

            # The warden reopened the block: the permit stands again.
            restored = await push(
                {"type": "booking.restored", "data": {"service": "wildlife", "ref": "WLP-77"}}
            )
            assert restored["updated"] is True
            assert trip.bookings[0].status == "booked"
            assert "open again" in (trip.bookings[0].notice or "")
            await push(closure)
            assert trip.bookings[0].status == "disrupted"

            await planner.request_closure_refund(trip, "WLP-77")
            assert calls == [
                (
                    "wildlife.request_closure_refund",
                    {"permit_no": "WLP-77", "reason": "Block closed on the safari date"},
                )
            ]
            assert trip.bookings[0].status == "refund_requested"

            await push(
                {"type": "refund.decided", "data": {"permit_no": "WLP-77", "status": "approved"}}
            )
            assert trip.bookings[0].status == "refund_approved"
    finally:
        use_jwks_transport(None)
