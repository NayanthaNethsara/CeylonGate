import uuid

from cg_sovereign import briefs
from cg_sovereign.cases import fill_missing_briefs
from cg_sovereign.db import get_database

from tests.pg_test_db import test_generate_structured as working_model
from tests.system import Gateway, as_citizen

NIC = "903450342V"


def group_request() -> dict:
    data = {"skill": "group_permit_request", "block": "yala-b5", "date": "2026-12-06", "jeeps": 3}
    message = {"messageId": str(uuid.uuid4()), "role": "ROLE_USER", "parts": [{"data": data}]}
    return {"jsonrpc": "2.0", "id": 1, "method": "SendMessage", "params": {"message": message}}


async def test_case_reaches_the_warden_without_a_model_and_gets_its_brief_later(
    gateway: Gateway, monkeypatch
) -> None:
    async def no_model(*_args, **_kwargs):
        return None

    monkeypatch.setattr(briefs, "generate_structured", no_model)
    sent = await gateway.internal(
        "POST", "/internal/citizen/a2a", json={"rpc": group_request()}, actor=as_citizen(NIC)
    )
    assert sent.status_code == 200, sent.text
    assert "error" not in sent.json()

    cases = "/internal/cases?state=awaiting_officer&skill=group_permit_request"
    waiting = (await gateway.sovereign.get(cases)).json()
    assert len(waiting) == 1 and waiting[0]["recommendation"] is None
    detail = (await gateway.sovereign.get(f"/internal/cases/{waiting[0]['id']}")).json()
    assert detail["brief"] == {}
    assert any("AI brief unavailable" in entry["note"] for entry in detail["timeline"])

    async with get_database().session() as session:
        assert await fill_missing_briefs(session) == []
    monkeypatch.setattr(briefs, "generate_structured", working_model)
    async with get_database().session() as session:
        assert await fill_missing_briefs(session) == [waiting[0]["id"]]

    detail = (await gateway.sovereign.get(f"/internal/cases/{waiting[0]['id']}")).json()
    assert detail["brief"]["recommendation"]
    assert detail["timeline"][-1]["note"] == "AI brief added"
