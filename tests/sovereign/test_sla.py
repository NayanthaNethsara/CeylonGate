from datetime import UTC, datetime, timedelta

from tests.system import Gateway


async def test_sovereign_sla_status_and_stats(gateway: Gateway) -> None:
    from cg_sovereign.db import get_database
    from cg_sovereign.models import Case

    now = datetime.now(UTC)
    async with get_database().session() as session:
        session.add_all(
            [
                Case(
                    id="case_breached",
                    a2a_task_id="tsk_breached",
                    context_id="ctx_breached",
                    partner_id="ptr_hillcountry",
                    partner_name="Hill Country",
                    skill="eta_application",
                    state="awaiting_officer",
                    sla_due_at=now - timedelta(minutes=15),
                ),
                Case(
                    id="case_due_soon",
                    a2a_task_id="tsk_due_soon",
                    context_id="ctx_due_soon",
                    partner_id="ptr_hillcountry",
                    partner_name="Hill Country",
                    skill="eta_application",
                    state="awaiting_officer",
                    sla_due_at=now + timedelta(minutes=30),
                ),
                Case(
                    id="case_ok",
                    a2a_task_id="tsk_ok",
                    context_id="ctx_ok",
                    partner_id="ptr_hillcountry",
                    partner_name="Hill Country",
                    skill="eta_application",
                    state="awaiting_officer",
                    sla_due_at=now + timedelta(hours=3),
                ),
                Case(
                    id="case_done",
                    a2a_task_id="tsk_done",
                    context_id="ctx_done",
                    partner_id="ptr_hillcountry",
                    partner_name="Hill Country",
                    skill="eta_application",
                    state="completed",
                    sla_due_at=now - timedelta(hours=1),
                ),
            ]
        )
        await session.commit()

    cases = (await gateway.sovereign.get("/internal/cases")).json()
    by_id = {row["id"]: row for row in cases}
    assert by_id["case_breached"]["sla_status"] == "breached"
    assert by_id["case_due_soon"]["sla_status"] == "due_soon"
    assert by_id["case_ok"]["sla_status"] == "ok"
    assert by_id["case_done"]["sla_status"] == "none"

    stats = (await gateway.sovereign.get("/internal/stats")).json()
    assert stats["awaiting_officer"] == 3
    assert stats["sla_breached"] == 1
    assert stats["sla_due_soon"] == 1
