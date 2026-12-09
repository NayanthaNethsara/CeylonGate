from cg_common.jobs import Job
from cg_common.outbox import relay_job
from cg_common.streams import Consumer

from cg_gateway.db import get_database
from cg_gateway.models import OutboxEvent, ProcessedEvent
from cg_gateway.services.case_updates import CASES_STREAM, handle_case_update
from cg_gateway.services.reconciliation import (
    RECONCILE_INTERVAL_SECONDS,
    reconcile_bookings,
)
from cg_gateway.services.webhooks import (
    WEBHOOK_RETRY_INTERVAL_SECONDS,
    process_due_webhook_retries,
)

JOBS = (
    Job("gateway.webhook_retries", WEBHOOK_RETRY_INTERVAL_SECONDS, process_due_webhook_retries),
    Job("gateway.reconcile_bookings", RECONCILE_INTERVAL_SECONDS, reconcile_bookings),
    relay_job("gateway.outbox", OutboxEvent, "gateway"),
)


def consumers() -> tuple[Consumer, ...]:
    """Built per process: a consumer's name identifies the process in its group."""
    return (
        Consumer(
            group="gateway-cases",
            stream=CASES_STREAM,
            handler=handle_case_update,
            database=get_database,
            processed=ProcessedEvent,
        ),
    )
