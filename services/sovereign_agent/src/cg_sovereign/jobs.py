import logging

from cg_common.errors import CGError
from cg_common.jobs import Job
from cg_common.outbox import relay_job
from cg_common.streams import Consumer
from sqlalchemy.ext.asyncio import AsyncSession

from cg_sovereign.cases import fill_missing_briefs
from cg_sovereign.db import get_database
from cg_sovereign.events import CASE_NOTES_STREAM, handle_case_note
from cg_sovereign.models import OutboxEvent, ProcessedEvent

logger = logging.getLogger(__name__)
BRIEF_INTERVAL_SECONDS = 60


async def fill_briefs(session: AsyncSession) -> None:
    """Add AI briefs to cases that reached an officer while the model was down."""
    try:
        await fill_missing_briefs(session)
    except CGError as error:
        logger.warning("brief job skipped: %s", error.message)


JOBS = (
    Job("sovereign.briefs", BRIEF_INTERVAL_SECONDS, fill_briefs),
    relay_job("sovereign.outbox", OutboxEvent, "sovereign-agent"),
)


def consumers() -> tuple[Consumer, ...]:
    return (
        Consumer(
            group="sovereign-case-notes",
            stream=CASE_NOTES_STREAM,
            handler=handle_case_note,
            database=get_database,
            processed=ProcessedEvent,
        ),
    )
