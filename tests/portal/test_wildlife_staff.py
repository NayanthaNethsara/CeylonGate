"""Wildlife staff work only for the park their office runs."""

from cg_common.internal import Actor

from tests.system import SLOT, Gateway, as_citizen, close_block

WARDEN = "k.perera@wildlife.gov.lk"
SUPERVISOR = "n.wickramasinghe@railway.gov.lk"
UDAWALAWE_WARDEN = "s.bandara@wildlife.gov.lk"


async def _udawalawe_warden(gateway: Gateway) -> dict[str, str]:
    from cg_portal.db import get_database
    from cg_portal.models import Staff

    async with get_database().session() as session:
        session.add(
            Staff(
                id="stf_bandara",
                name="S. Bandara",
                email=UDAWALAWE_WARDEN,
                department_id="wildlife",
                office_id="off_udawalawe",
                role="warden",
                status="active",
            )
        )
        await session.commit()
    return await gateway.staff(UDAWALAWE_WARDEN)


async def _refund(gateway: Gateway) -> tuple[dict[str, str], str]:
    """A citizen's permit on a closed Yala block, declined for a refund."""
    citizen = await gateway.citizen()
    await gateway.internal(
        "POST",
        "/internal/citizen/tools/wildlife.book_permit",
        json={"args": {"slot_id": SLOT, "pax": 2}},
        actor=as_citizen("903450342V"),
    )
    booking = (await gateway.portal.get("/citizen/bookings", headers=citizen)).json()[0]
    await close_block(gateway)
    assert await gateway.deliver_events() > 0
    declined = await gateway.portal.post(
        f"/citizen/bookings/{booking['id']}/decline-alternative", headers=citizen
    )
    assert declined.status_code == 200, declined.text
    return citizen, declined.json()["refund_id"]


async def test_park_status_is_for_wildlife_staff_only(gateway: Gateway) -> None:
    warden = await gateway.staff(WARDEN)
    supervisor = await gateway.staff(SUPERVISOR)

    blocks = await gateway.portal.get("/command-box/park-status", headers=warden)
    assert blocks.status_code == 200, blocks.text
    assert {block["block_id"] for block in blocks.json()} == {f"yala-b{n}" for n in range(1, 6)}
    refused = await gateway.portal.get("/command-box/park-status", headers=supervisor)
    assert refused.status_code == 403


async def test_a_warden_works_only_on_the_park_their_office_runs(gateway: Gateway) -> None:
    warden = await _udawalawe_warden(gateway)

    blocks = (await gateway.portal.get("/command-box/park-status", headers=warden)).json()
    assert blocks and all(block["block_id"].startswith("udawalawe-") for block in blocks)
    slots = (
        await gateway.portal.get("/command-box/park-slots?date=2026-12-06", headers=warden)
    ).json()
    assert slots and all(slot["block_id"].startswith("udawalawe-") for slot in slots)
    other_park_slots = await gateway.portal.get(
        "/command-box/park-slots?date=2026-12-06&block=yala-b1", headers=warden
    )
    assert other_park_slots.status_code == 403

    yala = await gateway.portal.post(
        "/command-box/blocks/yala-b2/status", headers=warden, json={"status": "closed"}
    )
    assert yala.status_code == 403
    own = await gateway.portal.post(
        "/command-box/blocks/udawalawe-b1/status",
        headers=warden,
        json={"status": "closed", "from_date": "2026-12-06", "to_date": "2026-12-07"},
    )
    assert own.status_code == 200, own.text
    assert own.json()["block"]["status"] == "closed"
    history = (await gateway.portal.get("/command-box/history", headers=warden)).json()
    assert any("Udawalawe Block 1" in entry["raw_text"] for entry in history)

    # Closure reminders come from this warden's own park.
    tasks = (await gateway.portal.get("/tasks", headers=warden)).json()
    assert any(task["type"] == "closure_review" for task in tasks)
    assert all("yala" not in task["id"] for task in tasks)

    # The gateway holds the same line for any caller, such as the officer MCP tools.
    elsewhere = Actor(
        kind="officer", id="stf_bandara", role="warden", department="wildlife", office="off_yala"
    )
    refused = await gateway.internal(
        "POST",
        "/internal/state-changes",
        json={"service": "wildlife", "action": "open_block", "target": "udawalawe-b1"},
        actor=elsewhere,
    )
    assert refused.status_code == 403


async def test_refunds_reach_only_their_park_and_can_be_rejected_with_a_reason(
    gateway: Gateway,
) -> None:
    citizen, refund_id = await _refund(gateway)
    other = await _udawalawe_warden(gateway)
    assert (await gateway.portal.get("/workbench/refunds", headers=other)).json() == []
    stolen = await gateway.portal.post(
        "/workbench/refunds/approve", headers=other, json={"refund_ids": [refund_id]}
    )
    assert stolen.status_code == 403

    warden = await gateway.staff(WARDEN)
    pending = (await gateway.portal.get("/workbench/refunds", headers=warden)).json()
    assert [row["block_id"] for row in pending if row["refund_id"] == refund_id] == ["yala-b5"]
    no_reason = await gateway.portal.post(
        "/workbench/refunds/reject", headers=warden, json={"refund_ids": [refund_id]}
    )
    assert no_reason.status_code == 422
    rejected = await gateway.portal.post(
        "/workbench/refunds/reject",
        headers=warden,
        json={"refund_ids": [refund_id], "note": "Permit was used on the morning drive"},
    )
    assert rejected.status_code == 200, rejected.text
    assert rejected.json()[0]["status"] == "rejected"
    entry = (await gateway.internal("GET", "/internal/audit?limit=1")).json()[0]
    assert entry["action"] == "wildlife.refund.rejected"
    assert entry["details"]["note"] == "Permit was used on the morning drive"

    # A decided refund stays decided.
    again = await gateway.portal.post(
        "/workbench/refunds/approve", headers=warden, json={"refund_ids": [refund_id]}
    )
    assert again.status_code == 409

    assert await gateway.deliver_events() > 0
    emails = (await gateway.portal.get("/citizen/notifications", headers=citizen)).json()
    assert "Permit was used on the morning drive" in str(emails)


async def test_overriding_the_permit_advice_needs_a_note(gateway: Gateway) -> None:
    citizen = await gateway.citizen()
    created = await gateway.portal.post(
        "/citizen/wildlife/group-requests",
        json={"block_id": "yala-b1", "date": "2026-12-06", "jeeps": 3, "preferred_start": "06:00"},
        headers=citizen,
    )
    assert created.status_code == 200, created.text
    warden = await gateway.staff(WARDEN)
    [case] = (await gateway.portal.get("/workbench/cases", headers=warden)).json()
    assert case["block"] == "yala-b1" and case["recommendation"] == "approve"

    other = await _udawalawe_warden(gateway)
    assert (await gateway.portal.get("/workbench/cases", headers=other)).json() == []
    assert not any(
        task["type"] == "group_permit"
        for task in (await gateway.portal.get("/tasks", headers=other)).json()
    )

    silent = await gateway.portal.post(
        f"/workbench/cases/{case['id']}/decision", headers=warden, json={"decision": "reject"}
    )
    assert silent.status_code == 422
    assert "note" in silent.json()["error"]["message"]
    explained = await gateway.portal.post(
        f"/workbench/cases/{case['id']}/decision",
        headers=warden,
        json={"decision": "reject", "note": "Block 1 is booked for a survey that day"},
    )
    assert explained.status_code == 200, explained.text
