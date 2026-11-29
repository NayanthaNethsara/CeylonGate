import time
from typing import Any

from cg_common.config import get_settings
from cg_portal import citizen_agent
from tests.system import RUN, SLOT, Gateway


def _tool_map(
    nic: str, conversation: citizen_agent.Conversation, trace: list[dict[str, str]]
) -> dict[str, Any]:
    return {fn.__name__: fn for fn in citizen_agent._tools(nic, conversation, trace)}


async def test_profile_hides_nics_and_resolves_companions_on_booking(gateway: Gateway) -> None:
    nic = "903450342V"
    conversation = citizen_agent.Conversation(nic=nic, last_seen=time.monotonic())
    trace: list[dict[str, str]] = []
    tools = _tool_map(nic, conversation, trace)

    profile = await tools["get_my_profile"]()
    assert profile["name"] == "Nimal Perera"
    assert len(profile["companions"]) == 2
    assert all("nic_no" not in comp for comp in profile["companions"])
    assert any(alert["alert_id"] == "ALT-SEED-01" for alert in profile["alerts"])
    assert all(item["kind"] == "mcp_resource" for item in trace)

    ack = await tools["acknowledge_alert"]("ALT-SEED-01")
    assert ack["acknowledged"] is True

    seat_proposal = tools["book_seats"](
        run_id=RUN,
        people=3,
        summary="3 seats on Podi Menike",
        companion_names=["Kumari", "Sunil"],
    )
    assert seat_proposal["status"] == "waiting_for_citizen"
    seat_pending = next(
        item for item in conversation.pending.values() if item.tool == "railways.book_seats"
    )
    assert seat_pending.args["travellers"] == [nic, "926781234V", "612340987V"]

    permit_proposal = tools["book_permit"](
        slot_id=SLOT,
        people=3,
        summary="Yala morning jeep for 3",
        companion_names=["spouse"],
    )
    assert permit_proposal["status"] == "waiting_for_citizen"
    permit_pending = next(
        item for item in conversation.pending.values() if item.tool == "wildlife.book_permit"
    )
    assert permit_pending.args["travellers"] == [nic, "926781234V", f"{nic}-G1"]

    citizen_agent._conversations["ses_comp"] = conversation
    citizen = await gateway.citizen(nic)
    try:
        confirmed = await gateway.portal.post(
            f"/citizen/sessions/ses_comp/pending/{permit_pending.id}/confirm",
            headers=citizen,
        )
        assert confirmed.status_code == 200, confirmed.text
        assert confirmed.json()["pax"] == 3
        assert confirmed.json()["fee_lkr"] == 0
    finally:
        citizen_agent._conversations.pop("ses_comp", None)


async def test_citizen_tool_validation_and_error_handling(gateway: Gateway) -> None:
    nic = "903450342V"
    conversation = citizen_agent.Conversation(nic=nic, last_seen=time.monotonic())
    trace: list[dict[str, str]] = []
    tools = _tool_map(nic, conversation, trace)

    bad_seats = tools["book_seats"](run_id=" ", people=0, summary="invalid")
    assert bad_seats["error"] == "VALIDATION_ERROR"

    bad_permit = tools["book_permit"](slot_id=SLOT, people=7, summary="too many")
    assert bad_permit["error"] == "VALIDATION_ERROR"

    bad_cancel = tools["cancel_booking"](service="immigration", ref="123", summary="bad")
    assert bad_cancel["error"] == "VALIDATION_ERROR"
    assert not conversation.pending

    missing_booking = await tools["get_train_booking"]("bkg_does_not_exist")
    assert missing_booking["error"] == "NOT_FOUND"
    assert trace[-1]["status"] == "error"


async def test_citizen_turn_fallbacks(monkeypatch: Any) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "citizen_model_provider", "gemini")
    monkeypatch.setattr(settings, "google_api_key", "")

    reply_offline, sid, trace, pending = await citizen_agent.citizen_turn(
        "903450342V", "හෙට දුම්රියක් තියෙනවද?", "si", None
    )
    assert sid == "offline"
    assert trace == [] and pending == []
    assert "not available" in reply_offline

    monkeypatch.setattr(settings, "google_api_key", "dummy-key")

    class BrokenRunner:
        def __init__(self, **_kwargs: Any) -> None:
            pass

        async def run_async(self, **_kwargs: Any) -> Any:
            raise RuntimeError("upstream unavailable")
            yield

    monkeypatch.setattr(citizen_agent, "Runner", BrokenRunner)
    reply_en, active_sid, _trace, _pending = await citizen_agent.citizen_turn(
        "903450342V", "Check Yala", "en", None
    )
    assert active_sid != "offline"
    assert "try again" in reply_en.lower()
