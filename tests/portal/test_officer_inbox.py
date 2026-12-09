from typing import Any

from tests.gateway.test_pipeline import FAMILY, HILL, consent_for
from tests.sovereign.test_a2a_flow import ETA_ITEM, send
from tests.system import Gateway, acting_as, as_officer, guest_token

WARDEN = "k.perera@wildlife.gov.lk"
OFFICER = "r.jayasinghe@immigration.gov.lk"
ACCOMMODATION = {
    "property_name": "Cinnamon Life Colombo",
    "booking_ref": "CL-1",
    "check_in": "2026-12-03",
    "check_out": "2026-12-05",
    "guest_count": 3,
}


async def inbox(gateway: Gateway, email: str) -> list[dict[str, Any]]:
    headers = await gateway.staff(email)
    return (await gateway.portal.get("/me/notifications", headers=headers)).json()


async def eta_with_an_officer(gateway: Gateway) -> tuple[dict[str, str], dict[str, Any], str]:
    """A partner's ETA application that reached an immigration officer."""
    agent = await gateway.partner_token(*HILL)
    guest = guest_token()
    consent, tokens = await consent_for(gateway, agent, [ETA_ITEM], FAMILY, guest)
    headers = {
        "Authorization": f"Bearer {await gateway.obo_token(guest, agent)}",
        "X-CG-Consent": consent,
    }
    data = {
        "skill": "eta_application",
        "travellers": tokens,
        "arrival_date": "2026-12-03",
        "departure_date": "2026-12-10",
        "purpose": "tourism",
    }
    sent = await gateway.client.post(
        "/a2a/sovereign", headers=headers, json=send({"parts": [{"data": data}]})
    )
    task = sent.json()["result"]["task"]
    await gateway.client.post(
        "/a2a/sovereign",
        headers=headers,
        json=send({"parts": [{"data": ACCOMMODATION}], "contextId": task["contextId"]}, task["id"]),
    )
    [case] = (await gateway.sovereign.get("/internal/cases?state=awaiting_officer")).json()
    return headers, task, case["id"]


async def test_a_new_case_reaches_every_officer_who_decides_it(gateway: Gateway) -> None:
    await eta_with_an_officer(gateway)
    assert await gateway.deliver_events() > 0
    [item] = await inbox(gateway, OFFICER)
    assert item["kind"] == "new" and item["unread"] is True
    assert "ETA application" in item["title"]
    assert await inbox(gateway, WARDEN) == []


async def test_an_answer_comes_back_to_the_officer_who_asked(gateway: Gateway) -> None:
    headers, task, case_id = await eta_with_an_officer(gateway)
    asked = await gateway.sovereign.post(
        f"/internal/cases/{case_id}/request-info",
        json={"question": "Please send the return flight number."},
        headers=acting_as(as_officer("stf_jayasinghe")),
    )
    assert asked.status_code == 200, asked.text
    officer = await gateway.staff(OFFICER)
    assert await gateway.deliver_events() > 0
    read = await gateway.portal.post("/me/notifications/read", headers=officer)
    assert read.status_code == 204

    # The officer has gone home; the partner answers the next morning.
    await gateway.client.post(
        "/a2a/sovereign",
        headers=headers,
        json=send(
            {"parts": [{"data": {"flight": "UL 554"}}], "contextId": task["contextId"]},
            task["id"],
        ),
    )
    assert await gateway.deliver_events() > 0
    items = await inbox(gateway, OFFICER)
    unread = [item for item in items if item["unread"]]
    assert [item["kind"] for item in unread] == ["answered"]
    assert unread[0]["case_id"] == case_id and "question you asked" in unread[0]["body"]


async def test_a_group_request_reaches_the_warden(gateway: Gateway) -> None:
    citizen = await gateway.citizen()
    await gateway.portal.post(
        "/citizen/wildlife/group-requests",
        json={"block_id": "yala-b1", "date": "2026-12-06", "jeeps": 3, "preferred_start": "06:00"},
        headers=citizen,
    )
    assert await gateway.deliver_events() > 0
    [item] = await inbox(gateway, WARDEN)
    assert "group safari request" in item["title"]


async def test_citizens_have_no_officer_inbox(gateway: Gateway) -> None:
    citizen = await gateway.citizen()
    response = await gateway.portal.get("/me/notifications", headers=citizen)
    assert response.status_code in (401, 403)
