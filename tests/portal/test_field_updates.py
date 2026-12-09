"""Field updates: an officer's conversation with the assistant that drafts park and train
changes. Nothing is published until the officer confirms the latest draft."""

from tests.system import Gateway

WARDEN = "k.perera@wildlife.gov.lk"
SUPERVISOR = "n.wickramasinghe@railway.gov.lk"


async def _say(gateway: Gateway, headers: dict[str, str], text: str, conversation: str | None):
    body = {"text": text} | ({"conversation_id": conversation} if conversation else {})
    response = await gateway.portal.post("/command-box/interpret", headers=headers, json=body)
    assert response.status_code == 200, response.text
    return response.json()


async def test_a_conversation_refines_one_draft_and_keeps_its_history(gateway: Gateway) -> None:
    warden = await gateway.staff(WARDEN)
    first = await _say(gateway, warden, "Close Block 1 for 2 days due to flooding", None)
    assert first["conversation_id"] == first["id"] and first["language"] == "en"
    assert [change["target"] for change in first["changes"]] == ["yala-b1"]

    second = await _say(
        gateway, warden, "Close Block 3 for 2 days due to flooding", first["conversation_id"]
    )
    assert second["conversation_id"] == first["conversation_id"]

    thread = (
        await gateway.portal.get(
            f"/command-box/conversations/{first['conversation_id']}", headers=warden
        )
    ).json()
    assert [message["status"] for message in thread] == ["replaced", "draft"]
    stale = await gateway.portal.post(
        f"/command-box/{first['id']}/confirm", headers=warden, json={}
    )
    assert stale.status_code == 409

    published = await gateway.portal.post(
        f"/command-box/{second['id']}/confirm", headers=warden, json={}
    )
    assert published.status_code == 200, published.text
    [listed] = (await gateway.portal.get("/command-box/conversations", headers=warden)).json()
    assert listed["id"] == first["conversation_id"]
    assert listed["status"] == "confirmed" and listed["messages"] == 2
    assert listed["title"].startswith("Close Block 1")
    history = (await gateway.portal.get("/command-box/history", headers=warden)).json()
    assert history[0]["id"] == second["id"] and history[0]["officer_name"] == "K. Perera"

    # Conversations are the officer's own.
    supervisor = await gateway.staff(SUPERVISOR)
    other = await gateway.portal.get(
        f"/command-box/conversations/{first['conversation_id']}", headers=supervisor
    )
    assert other.status_code == 404


async def test_language_comes_from_the_text_and_checks_are_flagged(gateway: Gateway) -> None:
    warden = await gateway.staff(WARDEN)
    sinhala = await _say(gateway, warden, "Close Block 2 for 1 day වැස්ස", None)
    assert sinhala["language"] == "si"
    # No reason given: the draft says the public will need one.
    assert any("reason" in warning for warning in sinhala["warnings"])

    supervisor = await gateway.staff(SUPERVISOR)
    unknown = await _say(
        gateway, supervisor, "Delay train 9999 by 20 min due to signal fault", None
    )
    assert unknown["changes"] == []
    assert any("9999" in warning for warning in unknown["warnings"])
