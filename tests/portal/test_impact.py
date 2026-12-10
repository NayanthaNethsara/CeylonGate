from datetime import timedelta

from cg_common.ids import new_id, user_ref
from cg_gateway.audit_log import append_audit
from cg_gateway.db import get_database as gateway_database
from cg_portal.db import get_database as portal_database
from cg_portal.models import CitizenPendingAction, CitizenSession, CitizenTask, utcnow

from tests.system import Gateway

NIC = "903450342V"
OWNER = user_ref(NIC)


async def test_impact_suppresses_counts_under_five(gateway: Gateway) -> None:
    now = utcnow()
    async with portal_database().session() as session:
        for idx in range(4):
            session.add(
                CitizenTask(
                    id=new_id("creq"),
                    user_ref=OWNER,
                    kind="park_closure",
                    external_ref=f"ref_{idx}",
                    title="Park closure",
                    detail={"reminded_at": now.isoformat()},
                    state="resolved",
                    waiting_on="none",
                    created_at=now - timedelta(minutes=20),
                    updated_at=now,
                    closed_at=now,
                )
            )
            session.add(
                CitizenSession(
                    id=new_id("cses"),
                    user_ref=OWNER,
                    language="si",
                    sealed_vault="",
                    summary="",
                    created_at=now,
                    last_seen_at=now,
                    expires_at=now + timedelta(days=30),
                )
            )
            session.add(
                CitizenPendingAction(
                    id=new_id("pbk"),
                    session_id=f"cses_{idx}",
                    user_ref=OWNER,
                    tool="wildlife.reschedule_permit",
                    sealed_args="",
                    summary="Move permit",
                    status="confirmed",
                )
            )
        await session.commit()

    public_resp = await gateway.portal.get("/impact")
    assert public_resp.status_code == 200, public_resp.text
    body = public_resp.json()
    assert body["min_count"] == 5
    assert body["office_trips_avoided"]["total"] is None
    assert body["office_trips_avoided"]["requests_completed"] is None
    assert body["one_tap"]["confirmed"] is None
    assert body["one_tap"]["offered"] is None
    assert body["one_tap"]["rate"] is None
    assert body["languages"]["total_chats"] is None
    assert body["languages"]["sinhala_tamil_share"] is None
    assert body["reminders"]["sent"] is None
    assert body["reminders"]["rate"] is None

    auditor = await gateway.staff("d.silva@ceylongate.gov.lk")
    auditor_resp = await gateway.portal.get("/auditor/impact", headers=auditor)
    assert auditor_resp.status_code == 200, auditor_resp.text
    assert auditor_resp.json()["office_trips_avoided"]["total"] is None


async def test_impact_reports_totals_and_medians_above_threshold(gateway: Gateway) -> None:
    now = utcnow()
    async with portal_database().session() as session:
        # 5 completed group permits (2 visits each = 10), durations 10..50m -> median 30.0
        for idx, mins in enumerate((10, 20, 30, 40, 50)):
            session.add(
                CitizenTask(
                    id=new_id("creq"),
                    user_ref=OWNER,
                    kind="group_permit",
                    external_ref=f"grp_{idx}",
                    title="Group safari",
                    detail={"reminded_at": (now - timedelta(hours=2)).isoformat()},
                    state="completed",
                    waiting_on="none",
                    created_at=now - timedelta(minutes=mins),
                    updated_at=now,
                    closed_at=now,
                )
            )
        # 1 expired reminded task so reminded=6, answered=5 (rate 5/6 = 0.8333)
        session.add(
            CitizenTask(
                id=new_id("creq"),
                user_ref=OWNER,
                kind="park_closure",
                external_ref="cls_exp",
                title="Closure",
                detail={"reminded_at": (now - timedelta(days=4)).isoformat()},
                state="expired",
                waiting_on="none",
                created_at=now - timedelta(days=8),
                updated_at=now,
                closed_at=now,
            )
        )
        # 6 pending actions: 5 confirmed, 1 withdrawn -> rate 5/6
        for idx in range(6):
            session.add(
                CitizenPendingAction(
                    id=new_id("pbk"),
                    session_id=f"ses_{idx}",
                    user_ref=OWNER,
                    tool="a2a.group_permit_reply",
                    sealed_args="",
                    summary="Accept",
                    status="confirmed" if idx < 5 else "withdrawn",
                )
            )
        # 10 chats: 5 si, 2 ta (si+ta = 7 >= 5, ta suppressed individually), 3 en (suppressed)
        for lang in ["si"] * 5 + ["ta"] * 2 + ["en"] * 3:
            session.add(
                CitizenSession(
                    id=new_id("cses"),
                    user_ref=OWNER,
                    language=lang,
                    sealed_vault="",
                    summary="",
                    created_at=now,
                    last_seen_at=now,
                    expires_at=now + timedelta(days=30),
                )
            )
        await session.commit()

    async with gateway_database().session() as gw_session:
        for idx in range(5):
            await append_audit(
                gw_session,
                actor_type="citizen",
                actor_id=OWNER,
                action="railways.rebook_booking",
                resource=f"bkg_{idx}",
                outcome="allowed",
            )
        await gw_session.commit()

    resp = await gateway.portal.get("/impact")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert NIC not in resp.text

    # 5 group_permit * 2 = 10 + 5 direct rebooks * 1 = 15
    assert data["office_trips_avoided"]["requests_completed"] == 10
    assert data["office_trips_avoided"]["total"] == 15

    ttd = {row["kind"]: row for row in data["time_to_decision"]}
    assert ttd["group_permit"]["count"] == 5
    assert ttd["group_permit"]["median_minutes"] == 30.0

    assert data["one_tap"] == {"confirmed": 5, "offered": 6, "rate": 0.8333}
    assert data["languages"]["total_chats"] == 10
    assert data["languages"]["sinhala_tamil_chats"] == 7
    assert data["languages"]["sinhala_tamil_share"] == 0.7
    assert data["languages"]["by_language"] == {"si": 5, "ta": None, "en": None}
    assert data["reminders"] == {"sent": 6, "answered": 5, "rate": 0.8333}


async def test_impact_secondary_suppression_and_retention_preservation(gateway: Gateway) -> None:
    from cg_portal.retention import purge

    # Seed old rows eligible for retention purge, plus a single small language cohort (en=2).
    old = utcnow() - timedelta(days=120)
    async with portal_database().session() as session:
        for idx in range(6):
            session.add(
                CitizenTask(
                    id=new_id("creq"),
                    user_ref=OWNER,
                    kind="park_closure",
                    external_ref=f"old_cls_{idx}",
                    title="Old closure",
                    detail={},
                    state="resolved",
                    waiting_on="none",
                    created_at=old - timedelta(minutes=15),
                    updated_at=old,
                    closed_at=old,
                )
            )
        for idx, lang in enumerate(["si"] * 6 + ["ta"] * 5 + ["en"] * 2):
            session.add(
                CitizenSession(
                    id=new_id("cses"),
                    user_ref=OWNER,
                    language=lang,
                    sealed_vault="",
                    summary="",
                    created_at=old,
                    last_seen_at=old,
                    expires_at=old + timedelta(days=30),
                )
            )
            session.add(
                CitizenPendingAction(
                    id=new_id("pbk"),
                    session_id=f"cses_{idx}",
                    user_ref=OWNER,
                    tool="wildlife.refund",
                    sealed_args="",
                    summary="Refund",
                    status="confirmed" if idx < 5 else "withdrawn",
                )
            )
        await session.commit()

    auditor = await gateway.staff("d.silva@ceylongate.gov.lk")
    before = (await gateway.portal.get("/auditor/impact", headers=auditor)).json()
    assert before["office_trips_avoided"]["total"] == 6
    assert before["languages"]["total_chats"] == 13
    # Secondary suppression hides both `en` (<5) and `ta` (smallest visible) so `en` stays hidden.
    assert before["languages"]["by_language"] == {"si": 6, "ta": None, "en": None}

    async with portal_database().session() as session:
        purged = await purge(session)
        assert purged["chats"] == 13 and purged["requests"] == 6

    after = (await gateway.portal.get("/auditor/impact", headers=auditor)).json()
    assert after["office_trips_avoided"]["total"] == 6
    assert after["languages"]["total_chats"] == 13
    assert after["languages"]["by_language"] == {"si": 6, "ta": None, "en": None}


async def test_demo_seed_history_clears_the_public_threshold(gateway: Gateway) -> None:
    from cg_portal.seed import DEMO_HISTORY, reset_and_seed

    async with portal_database().session() as session:
        await reset_and_seed(session, demo_history=True)

    body = (await gateway.portal.get("/impact")).json()
    closures = DEMO_HISTORY["task.completed.park_closure"]
    assert body["office_trips_avoided"]["total"] is not None
    assert body["office_trips_avoided"]["requests_completed"] >= closures
    assert body["one_tap"]["rate"] == 0.8
    assert body["languages"]["sinhala_tamil_share"] == 0.685
    assert body["reminders"]["sent"] == DEMO_HISTORY["reminded.sent"]
