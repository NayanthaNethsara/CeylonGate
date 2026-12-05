from datetime import UTC, datetime, timedelta

import httpx

from tests.system import Gateway


async def test_webhook_retry_queue_and_manual_retry(gateway: Gateway) -> None:
    from cg_common.auth import issue_local_token
    from cg_common.config import get_settings
    from cg_gateway.db import get_database
    from cg_gateway.models import Partner, WebhookDelivery
    from cg_gateway.services.webhooks import (
        deliver_signed,
        process_due_webhook_retries,
        use_webhook_transport,
    )

    attempts: list[int] = []
    status_sequence = [500, 502, 503, 504, 200]

    async def handler(_request: httpx.Request) -> httpx.Response:
        code = status_sequence[len(attempts)]
        attempts.append(code)
        return httpx.Response(code, json={"ok": 200 <= code < 300})

    use_webhook_transport(httpx.MockTransport(handler))
    try:
        async with get_database().session() as session:
            partner = await session.get(Partner, "ptr_hillcountry")
            assert partner is not None
            partner.webhook_url = "https://partner.example/webhook"
            await session.commit()

            delivery = await deliver_signed(
                session, partner, "task.updated", {"task_id": "tsk_retry_1"}
            )
            assert delivery.status == "retrying"
            assert delivery.attempt == 1
            assert delivery.status_code == 500
            assert delivery.next_retry_at is not None
            assert delivery.last_error == "HTTP 500"

            for expected_attempt in (2, 3, 4):
                row = await session.get(WebhookDelivery, delivery.id)
                assert row is not None
                row.next_retry_at = datetime.now(UTC) - timedelta(seconds=1)
                await session.commit()
                processed = await process_due_webhook_retries(session)
                assert processed == 1
                refreshed = await session.get(WebhookDelivery, delivery.id)
                assert refreshed is not None
                assert refreshed.attempt == expected_attempt

            failed = await session.get(WebhookDelivery, delivery.id)
            assert failed is not None
            assert failed.status == "failed"
            assert failed.next_retry_at is None
            assert failed.status_code == 504

        partner_user_token = issue_local_token(
            "partner.hill",
            email="ops@hillcountry.demo",
            name="Hill Country Ops",
            azp=get_settings().wso2_ceylongate_client_id,
            email_verified=True,
        )
        retried = await gateway.client.post(
            f"/partner/webhook/deliveries/{delivery.id}/retry",
            headers={"Authorization": f"Bearer {partner_user_token}"},
        )
        assert retried.status_code == 200, retried.text
        body = retried.json()
        assert body["status"] == "delivered"
        assert body["status_code"] == 200
        assert body["attempt"] == 5
        assert body["last_error"] is None
    finally:
        use_webhook_transport(None)


async def test_ensure_webhook_delivery_columns_migrates_legacy_pg_table(gateway: Gateway) -> None:
    from cg_gateway.db import ensure_webhook_delivery_columns, get_database
    from cg_gateway.models import SCHEMA
    from sqlalchemy import text

    db = get_database()
    async with db.engine.begin() as connection:
        await connection.execute(
            text(f"ALTER TABLE {SCHEMA}.webhook_deliveries DROP COLUMN IF EXISTS last_error")
        )
    await ensure_webhook_delivery_columns(db)
    await ensure_webhook_delivery_columns(db)
    async with db.engine.begin() as connection:
        rows = (
            await connection.execute(
                text(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_schema = :schema AND table_name = 'webhook_deliveries'"
                ),
                {"schema": SCHEMA},
            )
        ).all()
    cols = {row[0] for row in rows}
    assert {"payload", "status", "max_attempts", "next_retry_at", "last_error"} <= cols
