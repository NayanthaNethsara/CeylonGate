from datetime import UTC, datetime
from typing import Any

from cg_common.cache import get_cache
from cg_common.telemetry import current_trace_id

EVENTS_CHANNEL = "cg.events"


async def publish_event(event_type: str, data: dict[str, Any]) -> dict[str, Any]:
    event = {
        "type": event_type,
        "ts": datetime.now(UTC).isoformat(),
        "trace_id": current_trace_id(),
        "data": data,
    }
    await get_cache().publish(EVENTS_CHANNEL, event)
    return event
