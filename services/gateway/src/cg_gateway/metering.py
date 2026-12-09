from cg_common.ids import new_id
from cg_common.telemetry import current_trace_id
from sqlalchemy.ext.asyncio import AsyncSession

from cg_gateway.models import MeterEvent
from cg_gateway.policy import policy_value


async def record_fee(
    session: AsyncSession,
    *,
    partner_id: str | None,
    channel: str,
    action: str,
    ref_id: str | None,
    billable: bool = True,
    commit: bool = True,
) -> MeterEvent:
    fee = 0
    if channel == "partner" and billable:
        fee = int(await policy_value(session, f"fee.{action}"))
    event = MeterEvent(
        id=new_id("mtr"),
        partner_id=partner_id,
        channel=channel,
        service=action.split(".")[0],
        action=action,
        fee_lkr=fee,
        ref_id=ref_id,
        trace_id=current_trace_id(),
    )
    session.add(event)
    if commit:
        await session.commit()
    return event
