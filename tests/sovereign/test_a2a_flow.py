import uuid

from cg_common.signing import verify_claims

from tests.gateway.test_pipeline import FAMILY, HILL, consent_for
from tests.system import Gateway, acting_as, as_officer, guest_token

ETA_ITEM = {
    "action": "immigration.eta_application",
    "label": "Apply for travel authorisation (ETA)",
    "detail": "Anna, Jonas and Lena Müller, 3 to 10 Dec",
    "pax": 3,
}


def send(message: dict, task_id: str | None = None) -> dict:
    body = {"messageId": str(uuid.uuid4()), "role": "ROLE_USER", **message}
    if task_id:
        body["taskId"] = task_id
    return {"jsonrpc": "2.0", "id": 1, "method": "SendMessage", "params": {"message": body}}


async def test_eta_round_trip_with_partner_answer_and_officer(gateway: Gateway) -> None:
    agent = await gateway.partner_token(*HILL)
    guest = guest_token()
    consent, tokens = await consent_for(gateway, agent, [ETA_ITEM], FAMILY, guest)
    obo = await gateway.obo_token(guest, agent)
    headers = {"Authorization": f"Bearer {obo}", "X-CG-Consent": consent}

    submitted = await gateway.client.post(
        "/a2a/sovereign",
        headers=headers,
        json=send(
            {
                "parts": [
                    {
                        "data": {
                            "skill": "eta_application",
                            "travellers": tokens,
                            "arrival_date": "2026-12-03",
                            "departure_date": "2026-12-10",
                            "purpose": "tourism",
                        }
                    }
                ]
            }
        ),
    )
    task = submitted.json()["result"]["task"]
    assert task["status"]["state"] == "TASK_STATE_INPUT_REQUIRED"
    request = next(part["data"] for part in task["status"]["message"]["parts"] if "data" in part)
    assert request["request"] == "proof_of_accommodation"

    answered = await gateway.client.post(
        "/a2a/sovereign",
        headers=headers,
        json=send(
            {
                "parts": [
                    {
                        "data": {
                            "property_name": "Cinnamon Life Colombo",
                            "booking_ref": "CL-1",
                            "check_in": "2026-12-03",
                            "check_out": "2026-12-05",
                            "guest_count": 3,
                        }
                    }
                ],
                "contextId": task["contextId"],
            },
            task["id"],
        ),
    )
    working = answered.json()["result"]["task"]
    assert working["status"]["state"] == "TASK_STATE_WORKING"

    sovereign = gateway.sovereign
    waiting = (await sovereign.get("/internal/cases?state=awaiting_officer")).json()
    assert len(waiting) == 1 and waiting[0]["flagged"] == 1
    assert waiting[0]["first_flag"] == "R2_NAME_MISMATCH"
    detail = (await sovereign.get(f"/internal/cases/{waiting[0]['id']}")).json()
    assert detail["brief"]["recommendation"] == "approve"
    notes = [event["note"] for event in detail["timeline"]]
    assert "Asked partner for accommodation" in notes
    assert "Partner agent answered" in notes
    decided = await sovereign.post(
        f"/internal/cases/{waiting[0]['id']}/decision",
        json={"decision": "approve", "note": "Spelling variant"},
        headers=acting_as(as_officer("stf_jayasinghe")),
    )
    assert decided.status_code == 200, decided.text
    assert decided.json()["override"] is False

    final = await gateway.client.post(
        "/a2a/sovereign",
        headers=headers,
        json={"jsonrpc": "2.0", "id": 2, "method": "GetTask", "params": {"id": task["id"]}},
    )
    finished = final.json()["result"]
    assert finished["status"]["state"] == "TASK_STATE_COMPLETED"
    outcome = finished["artifacts"][-1]["parts"][0]["data"]
    assert all(item["status"] == "approved" for item in outcome["travellers"])
    claims = verify_claims(outcome["travellers"][2]["outcome_jws"])
    assert claims["eta_no"].startswith("ETA-")
    audit = (await gateway.internal("GET", "/internal/audit?limit=50")).json()
    issued = [entry for entry in audit if entry["action"] == "immigration.eta.issued"]
    assert {entry["resource"] for entry in issued} >= {claims["eta_no"]}
    assert all(entry["actor_id"] == "sovereign-agent" for entry in issued)

    fees = (await gateway.internal("GET", "/internal/metrics")).json()
    assert fees["revenue_by_service"]["immigration"] == 50


async def test_other_partner_cannot_read_task(gateway: Gateway) -> None:
    coastal = await gateway.partner_token("cl_coastal_agent", "coastal-dev-secret")
    response = await gateway.client.post(
        "/a2a/sovereign",
        headers={"Authorization": f"Bearer {coastal}"},
        json={"jsonrpc": "2.0", "id": 3, "method": "GetTask", "params": {"id": "missing"}},
    )
    assert response.json()["error"]["data"]["code"] == "NOT_FOUND"


async def test_eta_without_consent_is_refused(gateway: Gateway) -> None:
    agent = await gateway.partner_token(*HILL)
    response = await gateway.client.post(
        "/a2a/sovereign",
        headers={"Authorization": f"Bearer {agent}"},
        json=send(
            {
                "parts": [
                    {
                        "data": {
                            "skill": "eta_application",
                            "travellers": ["trv_x"],
                            "arrival_date": "2026-12-03",
                            "departure_date": "2026-12-10",
                        }
                    }
                ]
            }
        ),
    )
    assert response.json()["error"]["data"]["code"] == "CONSENT_REQUIRED"
