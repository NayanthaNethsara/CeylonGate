from cg_common.jobs import Job

from cg_gateway.services.webhooks import (
    WEBHOOK_RETRY_INTERVAL_SECONDS,
    process_due_webhook_retries,
)

JOBS = (
    Job("gateway.webhook_retries", WEBHOOK_RETRY_INTERVAL_SECONDS, process_due_webhook_retries),
)
