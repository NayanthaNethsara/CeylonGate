"""The concierge conversation on its ADK workflow graph, against a fake CeylonGate: it asks
what it needs, proposes a multi-hotel plan from live checks, holds and asks for consent,
books in the background, and posts the late answers (A2A, fleet agent) into the chat."""

from collections.abc import AsyncGenerator
from datetime import date, datetime
from typing import Any

import pytest
from cg_hotel import concierge_flow, fleet, gateway_client, planner, rooms, store
from cg_hotel.concierge_flow import run_turn
from google.adk.models import BaseLlm, LlmRequest, LlmResponse
from google.genai import types

TODAY = date(2026, 12, 10)

TIMETABLE = {
    "1001": ("Intercity Express", "Colombo Fort", "Kandy", "07:00:00", "09:30:00", 2200),
    "1005": ("Podi Menike", "Kandy", "Ella", "08:45:00", "15:10:00", 3000),
    "1015": ("Udarata Menike", "Kandy", "Ella", "11:10:00", "17:35:00", 3000),
}


class FakeGateway:
    def __init__(self) -> None:
        self.calls: list[str] = []
        self.consent_items: list[dict[str, Any]] = []
        self.consent_status = "pending"
        self.task_state = "TASK_STATE_WORKING"
        self.closed_blocks = {"yala-b1": "Flooded track"}

    def runs(self, origin: str, destination: str, day: str) -> list[dict[str, Any]]:
        return [
            {
                "run_id": f"{no}-{day}-first",
                "train_no": no,
                "name": name,
                "origin": start,
                "destination": end,
                "depart_time": depart,
                "arrive_time": arrive,
                "fare_lkr": fare,
                "status": "running",
                "delay_minutes": 0,
                "platform": "1",
                "available_for_you": 12,
            }
            for no, (name, start, end, depart, arrive, fare) in TIMETABLE.items()
            if start == origin and end == destination
        ]

    async def call_mcp(
        self, tool: str, args: dict[str, Any], token: str, consent_id: str | None = None
    ) -> dict[str, Any]:
        self.calls.append(tool)
        if tool == "railways.search_trains":
            return {"runs": self.runs(args["origin"], args["destination"], args["date"])}
        if tool == "railways.get_train_schedule":
            name, start, end, depart, arrive, _ = TIMETABLE[args["train_no"]]
            return {
                "train": {
                    "name": name,
                    "origin": start,
                    "destination": end,
                    "depart_time": depart,
                    "arrive_time": arrive,
                }
            }
        if tool == "wildlife.get_park_status":
            return {
                "park": "yala",
                "blocks": [
                    {
                        "block_id": f"yala-b{n}",
                        "name": f"Block {n}",
                        "status": "closed" if f"yala-b{n}" in self.closed_blocks else "open",
                        "reason": self.closed_blocks.get(f"yala-b{n}"),
                    }
                    for n in range(1, 6)
                ],
            }
        if tool == "wildlife.search_slots":
            return {
                "slots": [
                    {
                        "slot_id": f"yala-b{n}-{args['date']}-{session}",
                        "block_id": f"yala-b{n}",
                        "session": session,
                        "available_for_you": 0 if f"yala-b{n}" in self.closed_blocks else 4,
                    }
                    for n in range(1, 6)
                    for session in ("morning", "afternoon")
                ]
            }
        if tool == "wildlife.list_parks":
            return {
                "parks": [
                    {"park_id": "yala", "entry_fee_foreign_lkr": 12000, "jeep_fee_lkr": 14000}
                ]
            }
        if tool == "railways.book_seats":
            assert consent_id == "cns_1"
            return {"pnr": f"PNR{len(self.calls)}", "seats": len(args["travellers"])}
        if tool == "wildlife.book_permit":
            assert consent_id == "cns_1"
            return {"permit_no": f"WLP-{len(self.calls)}"}
        raise AssertionError(f"unexpected tool {tool}")

    async def create_consent_request(self, purpose, items, travellers) -> dict[str, Any]:
        self.consent_items = items
        return {
            "consent_request_id": "creq_1",
            "consent_url": "http://cg/consent/creq_1",
            "traveller_tokens": [
                {"token": f"tok_{i}", "name": person["name"]} for i, person in enumerate(travellers)
            ],
        }

    async def read_consent_request(self, request_id: str, token: str) -> dict[str, Any]:
        approved = self.consent_status == "approved"
        return {"status": self.consent_status, "consent_id": "cns_1" if approved else None}

    def task(self) -> dict[str, Any]:
        task: dict[str, Any] = {
            "id": "task_1",
            "contextId": "ctx_1",
            "status": {
                "state": self.task_state,
                "message": {"parts": [{"text": "With an officer"}]},
            },
        }
        if self.task_state == "TASK_STATE_COMPLETED":
            task["status"]["message"]["parts"] = [{"text": "Decision made"}]
            task["artifacts"] = [
                {
                    "parts": [
                        {
                            "data": {
                                "travellers": [
                                    {
                                        "traveller": f"tok_{i}",
                                        "status": "approved",
                                        "eta_no": f"ETA{i}",
                                    }
                                    for i in range(3)
                                ]
                            }
                        }
                    ]
                }
            ]
        return task

    async def a2a_send(self, data, token, consent_id=None, task_id=None, context_id=None):
        self.calls.append(f"a2a:{data.get('skill', data.get('booking_ref'))}")
        return {"result": {"task": self.task()}}

    async def a2a_get_task(self, task_id: str, token: str) -> dict[str, Any]:
        self.calls.append("a2a:get")
        return {"result": self.task()}


@pytest.fixture
def gw(monkeypatch) -> FakeGateway:
    fake = FakeGateway()
    for name in (
        "call_mcp",
        "create_consent_request",
        "read_consent_request",
        "a2a_send",
        "a2a_get_task",
    ):
        monkeypatch.setattr(gateway_client, name, getattr(fake, name))

    async def token(*_args: Any) -> str:
        return "token"

    monkeypatch.setattr(gateway_client, "agent_token", token)
    monkeypatch.setattr(fleet, "_today", lambda: TODAY)
    monkeypatch.setattr(fleet, "_now", lambda: datetime(2026, 12, 12, 6, 0))
    planner.reset_sessions()
    fleet.reset_rides()
    rooms.reset_rooms()
    store.use_store(None)
    concierge_flow.use_model(None)
    return fake


async def _say(session: planner.TripSession, text: str) -> planner.TripStateOut:
    return await run_turn(session, text, TODAY)


async def test_concierge_asks_then_plans_holds_and_books_in_the_background(gw) -> None:
    session = planner.get_or_create_session(None, "anna")

    first = await _say(session, "Plan a trip to Sri Lanka")
    assert first.stage == "gather" and "When do you land" in first.reply
    assert first.suggestions[0] == "Landing 13 Dec, 7 days"

    second = await _say(session, first.suggestions[0])
    assert "Who is travelling" in second.reply and second.brief.days == 7

    third = await _say(session, "All three of us")
    assert "What would make this trip" in third.reply and third.brief.pax == 3

    plan = await _say(session, "A bit of everything")
    assert plan.stage == "proposed"
    hotels = [leg.title for day in plan.itinerary for leg in day.legs if leg.source == "hotel"]
    assert hotels == [
        "Cinnamon Life Colombo",
        "Cinnamon Citadel Kandy",
        "Cinnamon Wild Yala",
        "Cinnamon Bey Beruwala",
    ]
    legs = [leg for day in plan.itinerary for leg in day.legs]
    trains = [leg for leg in legs if leg.source == "railways"]
    assert [leg.title.split(" · ")[1] for leg in trains] == [
        "Colombo Fort to Kandy",
        "Kandy to Ella",
    ]
    safari = next(leg for leg in legs if leg.source == "wildlife")
    assert safari.title == "Yala safari · Block 5"
    assert safari.note and "Block 1 is closed (Flooded track)" in safari.note
    assert sum(1 for leg in legs if leg.source == "fleet") >= 6
    assert plan.estimate and plan.estimate.total_lkr > 0
    assert len(plan.itinerary) == 8  # day 0 (ETA) and days 1 to 7
    assert "concierge_workflow" in [step.name for step in plan.tool_trace]

    held = await _say(session, "Hold it and send the consent")
    assert held.stage == "awaiting_consent" and held.consent
    assert {item["action"] for item in gw.consent_items} == {
        "railways.book_seats",
        "wildlife.book_permit",
        "immigration.eta_application",
    }
    assert all(
        leg.status == "held" for day in held.itinerary for leg in day.legs if leg.source == "hotel"
    )

    waiting = await _say(session, "I've approved it, complete the bookings")
    assert waiting.stage == "awaiting_consent" and "still shows" in waiting.reply

    # The guest approves on CeylonGate and doesn't come back to say so: the watcher notices.
    gw.consent_status = "approved"
    assert await planner.watch_consents_once() == 1
    noticed = planner.view_session(session)
    assert noticed.consent and noticed.consent.status == "approved"
    assert noticed.messages[-1].kind == "update" and noticed.messages[-1].source == "CeylonGate"
    assert noticed.messages[-1].tone == "success"
    assert noticed.suggestions[0] == "Complete the bookings"
    assert await planner.watch_consents_once() == 0

    booking = await _say(session, "Done, I approved it")
    # The fake gateway answers at once, so the job may already be done by the time the
    # turn returns; against the real one the stage reads "booking" for a while.
    assert booking.stage in ("booking", "booked") and "keep chatting" in booking.reply

    # The chat stays open while the job runs.
    meanwhile = await _say(session, "What are you booking now?")
    assert meanwhile.reply

    await planner.wait_for_booking(session.session_id)
    done = planner.view_session(session)
    assert done.stage == "booked"
    assert {b.source for b in done.bookings} == {"hotel", "railways", "wildlife", "fleet"}
    fleet_legs = [leg for day in done.itinerary for leg in day.legs if leg.source == "fleet"]
    assert {leg.status for leg in fleet_legs} == {"planned", "scheduled"}
    first_ride = fleet_legs[0]
    assert first_ride.status == "scheduled" and first_ride.note  # driver assigned
    update = next(m for m in done.messages if m.kind == "update" and m.source == "Concierge")
    assert update.text.startswith("All booked") and update.tone == "success"
    assert {job.kind for job in done.jobs} == {"booking", "government", "fleet"}

    # Hours later the officer decides: the signed webhook lands and the chat hears about it.
    gw.task_state = "TASK_STATE_COMPLETED"
    assert await planner.on_task_update("task_1", "completed", "Decision made")
    after = planner.view_session(session)
    assert after.messages[-1].source == "Department of Immigration"
    assert "ETA approved for Anna Müller, Jonas Müller, Lena Müller" in after.messages[-1].text
    assert after.messages[-1].tone == "success"
    assert next(j for j in after.jobs if j.kind == "government").state == "done"

    # Days later the fleet agent confirms the next drives and posts that too.
    confirmed = await planner.run_fleet_agent_once(datetime(2026, 12, 14, 9, 0))
    assert confirmed
    assert planner.view_session(session).messages[-1].source == "Cinnamon fleet agent"


async def test_far_off_dates_wait_for_sales_to_open(gw) -> None:
    session = planner.get_or_create_session(None, "anna")
    plan = await _say(
        session, "Plan 6 days from 2027-02-10 for 2 people, wildlife and trains please"
    )
    assert plan.stage == "proposed"
    legs = [leg for day in plan.itinerary for leg in day.legs]
    later = [leg for leg in legs if leg.status == "later"]
    assert later and all("go on sale" in (leg.note or "") for leg in later)
    assert "railways.search_trains" not in gw.calls


async def test_changing_the_plan_after_holding_releases_the_rooms(gw) -> None:
    session = planner.get_or_create_session(None, "anna")
    await _say(session, "5 days from 14 Dec for 3 people, wildlife and beach")
    held = await _say(session, "Book it")
    refs = [leg.reference for day in held.itinerary for leg in day.legs if leg.source == "hotel"]
    changed = await _say(session, "Make it 7 days")
    assert changed.stage == "proposed" and changed.consent is None
    assert all(rooms._bookings[ref].status == "released" for ref in refs if ref)


class ScriptedModel(BaseLlm):
    model: str = "scripted"
    writes: list[str] = []

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        system = str(llm_request.config.system_instruction or "")
        if system.startswith(concierge_flow.READER_MARKER):
            text = '{"intent": "plan", "days": 6, "pax": 2, "interests": ["beach"]}'
        else:
            text = self.writes.pop(0) if self.writes else ""
        yield LlmResponse(content=types.Content(role="model", parts=[types.Part(text=text)]))


async def test_model_reads_the_message_and_bad_writing_falls_back_to_the_draft(gw) -> None:
    model = ScriptedModel(writes=["Your beach week is booked under CB-ZZZZZ!"])
    concierge_flow.use_model(model)
    try:
        session = planner.get_or_create_session(None, "anna")
        plan = await _say(session, "somewhere warm from 14 Dec, my partner and me")
        assert plan.brief.pax == 2 and plan.brief.interests == ["beach"]
        # The writer invented a booking reference: the draft goes out instead.
        assert "CB-ZZZZZ" not in plan.reply and plan.reply.startswith("Here is your")
        assert any("check_reply.unknown_reference" in s.detail for s in plan.tool_trace)
    finally:
        concierge_flow.use_model(None)


class BusyModel(BaseLlm):
    model: str = "busy"
    calls: int = 0

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        self.calls += 1
        raise RuntimeError("503 UNAVAILABLE: the model is under high demand")
        yield  # pragma: no cover


async def test_a_busy_model_falls_back_to_the_rules_without_losing_the_turn(gw) -> None:
    busy = BusyModel()
    concierge_flow.use_model(concierge_flow.FallbackModel(model="busy", primary=busy))
    try:
        session = planner.get_or_create_session(None, "anna")
        first = await _say(session, "Plan a trip to Sri Lanka")
        assert first.stage == "gather" and "When do you land" in first.reply
        plan = await _say(
            session,
            "Landing 13 Dec for 5 days, all three of us, the Kandy-Ella train and a Yala safari",
        )
        assert plan.stage == "proposed" and plan.reply.startswith("Here is your")
        # One failure starts the cool-off: later calls skip the model instead of waiting on it.
        assert busy.calls == 1
    finally:
        concierge_flow.use_model(None)


class CountingModel(BaseLlm):
    model: str = "counting"
    reads: int = 0

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        system = str(llm_request.config.system_instruction or "")
        if system.startswith(concierge_flow.READER_MARKER):
            self.reads += 1
        text = "{}" if system.startswith(concierge_flow.READER_MARKER) else ""
        yield LlmResponse(content=types.Content(role="model", parts=[types.Part(text=text)]))


async def test_tapped_answer_chips_skip_the_reader_model(gw) -> None:
    model = CountingModel()
    concierge_flow.use_model(model)
    try:
        session = planner.get_or_create_session(None, "anna")
        first = await _say(session, "Plan a trip to Sri Lanka")
        second = await _say(session, first.suggestions[0])
        assert "Who is travelling" in second.reply and second.reply.startswith("Lovely, landing")
        await _say(session, "All three of us")
        # Only the free-text message needed the model; the chips are read by the rules.
        assert model.reads == 1
        assert any("brief_reader.chip" in step.detail for step in session.tool_trace)
    finally:
        concierge_flow.use_model(None)


async def test_the_plan_runs_its_live_checks_together_and_once(gw, monkeypatch) -> None:
    import asyncio
    import json

    seen: list[str] = []
    in_flight = 0
    most = 0

    async def watched(tool: str, args: dict[str, Any], token: str, consent_id: str | None = None):
        nonlocal in_flight, most
        seen.append(f"{tool} {json.dumps(args, sort_keys=True)}")
        in_flight += 1
        most = max(most, in_flight)
        await asyncio.sleep(0.01)
        in_flight -= 1
        return await gw.call_mcp(tool, args, token, consent_id)

    monkeypatch.setattr(gateway_client, "call_mcp", watched)
    session = planner.get_or_create_session(None, "anna")
    plan = await _say(session, "Landing 13 Dec for 7 days, all three of us, a bit of everything")
    assert plan.stage == "proposed"
    assert most > 1
    assert len(seen) == len(set(seen))
    assert sum(call.startswith("wildlife.list_parks") for call in seen) == 1
