from httpx import AsyncClient

RUN = "1005-2026-12-05-second"


async def test_requests_without_internal_token_are_refused(sandbox_client: AsyncClient) -> None:
    response = await sandbox_client.get("/railways/trains", headers={"X-Internal-Token": "wrong"})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"


async def test_december_runs_are_near_full_for_partners(sandbox_client: AsyncClient) -> None:
    run = (await sandbox_client.get(f"/railways/runs/{RUN}")).json()
    assert run["capacity"] == 120
    assert run["citizen_quota"] == 36
    assert run["available_partner"] < run["available_citizen"]
    assert run["load_factor"] >= 0.7


async def test_partner_booking_beyond_share_gets_quota_refusal(sandbox_client: AsyncClient) -> None:
    run = (await sandbox_client.get(f"/railways/runs/{RUN}")).json()
    assert run["available_partner"] == 6
    response = await sandbox_client.post(
        "/railways/bookings",
        json={"run_id": RUN, "travellers": [f"T{n}" for n in range(7)], "channel": "partner"},
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "NO_PARTNER_AVAILABILITY"


async def test_citizen_books_from_quota_and_cancel_restores(sandbox_client: AsyncClient) -> None:
    before = (await sandbox_client.get(f"/railways/runs/{RUN}")).json()
    booked = await sandbox_client.post(
        "/railways/bookings",
        json={"run_id": RUN, "travellers": ["903450342V", "C2", "C3", "C4"], "channel": "citizen"},
    )
    assert booked.status_code == 201
    after = (await sandbox_client.get(f"/railways/runs/{RUN}")).json()
    assert after["booked_citizen"] == before["booked_citizen"] + 4
    await sandbox_client.delete(f"/railways/bookings/{booked.json()['pnr']}")
    restored = (await sandbox_client.get(f"/railways/runs/{RUN}")).json()
    assert restored["booked_citizen"] == before["booked_citizen"]


async def test_added_carriage_is_split_by_quota(sandbox_client: AsyncClient) -> None:
    run = (await sandbox_client.post(f"/railways/runs/{RUN}/carriages", json={"seats": 60})).json()
    assert run["capacity"] == 180
    assert run["citizen_quota"] == 54
    assert run["carriages"] == 2


async def test_closed_block_refuses_permits_in_window(sandbox_client: AsyncClient) -> None:
    await sandbox_client.post(
        "/wildlife/blocks/yala-b1/status",
        json={
            "status": "closed",
            "closed_from": "2026-12-04",
            "closed_to": "2026-12-06",
            "reason": "flooding",
        },
    )
    blocks = (await sandbox_client.get("/wildlife/parks/yala/status?date=2026-12-05")).json()
    assert {block["block_id"]: block["status"] for block in blocks}["yala-b1"] == "closed"
    refused = await sandbox_client.post(
        "/wildlife/permits",
        json={
            "slot_id": "yala-b1-2026-12-05-morning",
            "pax": 3,
            "travellers": ["A"],
            "channel": "partner",
        },
    )
    assert refused.json()["error"]["code"] == "BLOCK_CLOSED"
    allowed = await sandbox_client.post(
        "/wildlife/permits",
        json={
            "slot_id": "yala-b5-2026-12-05-morning",
            "pax": 3,
            "travellers": ["A"],
            "channel": "partner",
        },
    )
    assert allowed.status_code == 201
    assert allowed.json()["permit_no"].startswith("YL-B5-")


async def test_group_request_counter_offer_then_accept_issues_permits(
    sandbox_client: AsyncClient,
) -> None:
    created = (
        await sandbox_client.post(
            "/wildlife/group-requests",
            json={"block_id": "yala-b5", "date": "2026-12-12", "jeeps": 3, "start_time": "06:00"},
        )
    ).json()
    offered = await sandbox_client.patch(
        f"/wildlife/group-requests/{created['request_id']}",
        json={"status": "counter_offered", "decided_start_time": "06:30"},
    )
    assert offered.json()["permit_nos"] == []
    accepted = await sandbox_client.patch(
        f"/wildlife/group-requests/{created['request_id']}", json={"status": "accepted"}
    )
    assert len(accepted.json()["permit_nos"]) == 3


async def test_immigration_records_for_name_mismatch_case(sandbox_client: AsyncClient) -> None:
    history = (await sandbox_client.get("/immigration/history/C01X449271")).json()
    assert history[0]["name_on_record"] == "Lena Mueller"
    assert (await sandbox_client.get("/immigration/watchlist/W00000001")).json()["listed"]
    assert not (await sandbox_client.get("/immigration/watchlist/C01X338815")).json()["listed"]
