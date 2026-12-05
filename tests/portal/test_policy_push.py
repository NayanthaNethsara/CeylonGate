from cg_portal.db import get_database
from cg_portal.policies import push_values, snapshot_version

from tests.system import PORTAL_HEADERS, Gateway

SOVEREIGN_HEADERS = {"X-Internal-Token": "test-sovereign-token"}


async def _push(gateway: Gateway, version: int, change_id: str, lifetime: int):
    return await gateway.internal(
        "PUT",
        "/internal/policies",
        json={
            "version": version,
            "change_id": change_id,
            "values": {"consent.lifetime_minutes": lifetime},
        },
    )


async def test_gateway_applies_newer_ignores_same_and_refuses_older(gateway: Gateway) -> None:
    newer = await _push(gateway, 500, "pch_a", 25)
    same = await _push(gateway, 500, "pch_a", 99)
    older = await _push(gateway, 499, "pch_old", 5)
    values = (await gateway.internal("GET", "/internal/policies")).json()
    audit = (await gateway.internal("GET", "/internal/audit?limit=5")).json()

    assert newer.json() == {"version": 500, "applied": True}
    assert same.json() == {"version": 500, "applied": False}
    assert older.status_code == 409
    assert values["consent.lifetime_minutes"] == 25
    applied = [entry for entry in audit if entry["action"] == "policy.applied"]
    assert len(applied) == 1
    assert applied[0]["details"]["change_id"] == "pch_a"
    assert applied[0]["details"]["changed"] == ["consent.lifetime_minutes"]


async def test_sovereign_refuses_an_older_rule_snapshot(gateway: Gateway) -> None:
    rules = "/internal/rules"
    body = {"version": 300, "change_id": "pch_b", "values": {"R6_STAY_LENGTH.max_days": 45}}
    applied = await gateway.sovereign.put(rules, json=body)
    stale = await gateway.sovereign.put(
        rules, json={**body, "version": 299, "values": {"R6_STAY_LENGTH.max_days": 10}}
    )
    assert applied.json()["applied"] is True
    assert stale.status_code == 409
    assert (await gateway.sovereign.get(rules)).json()["R6_STAY_LENGTH.max_days"] == 45


async def test_only_the_portal_may_push_policy(gateway: Gateway) -> None:
    body = {"version": 900, "values": {}}
    refused = await gateway.client.put("/internal/policies", json=body, headers=SOVEREIGN_HEADERS)
    allowed = await gateway.client.put("/internal/policies", json=body, headers=PORTAL_HEADERS)
    assert refused.status_code == 403
    assert allowed.status_code == 200


async def test_repeated_push_brings_a_lagging_enforcer_up_to_date(gateway: Gateway) -> None:
    async with get_database().session() as session:
        version, _ = await snapshot_version(session)
        await push_values(session)
        await push_values(session)
    audit = (await gateway.internal("GET", "/internal/audit?limit=10")).json()
    applied = [entry for entry in audit if entry["action"] == "policy.applied"]
    assert len(applied) == 1
    assert applied[0]["details"]["version"] == version
