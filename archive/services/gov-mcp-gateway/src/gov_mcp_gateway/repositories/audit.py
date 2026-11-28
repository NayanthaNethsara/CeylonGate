from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from gov_mcp_gateway.db.models import AuditLog


async def create_audit_log(
    session: AsyncSession,
    *,
    subject: str,
    actor_agent_id: str | None,
    actor_type: str,
    client_id: str | None,
    action: str,
    resource: str,
    scope_used: str,
    fee_lkr: int,
    status: str = "ALLOWED",
    detail: str | None = None,
) -> AuditLog:
    entry = AuditLog(
        subject=subject,
        actor_agent_id=actor_agent_id,
        actor_type=actor_type,
        client_id=client_id,
        action=action,
        resource=resource,
        scope_used=scope_used,
        fee_lkr=fee_lkr,
        status=status,
        detail=detail,
    )
    session.add(entry)
    await session.flush()
    return entry


async def list_audit_logs(session: AsyncSession, limit: int = 50) -> list[AuditLog]:
    result = await session.scalars(
        select(AuditLog).order_by(AuditLog.timestamp.desc(), AuditLog.id.desc()).limit(limit)
    )
    return list(result)


async def get_governance_metrics(session: AsyncSession) -> dict[str, int]:
    stmt = select(
        func.count(AuditLog.id),
        func.coalesce(func.sum(case((AuditLog.status == "ALLOWED", 1), else_=0)), 0),
        func.coalesce(func.sum(case((AuditLog.status == "DENIED", 1), else_=0)), 0),
        func.coalesce(func.sum(case((AuditLog.fee_lkr > 0, 1), else_=0)), 0),
        func.coalesce(
            func.sum(case(((AuditLog.fee_lkr == 0) & (AuditLog.status == "ALLOWED"), 1), else_=0)),
            0,
        ),
        func.coalesce(func.sum(AuditLog.fee_lkr), 0),
    )
    row = (await session.execute(stmt)).one()
    return {
        "total_calls": int(row[0]),
        "allowed_calls": int(row[1]),
        "denied_calls": int(row[2]),
        "commercial_calls": int(row[3]),
        "free_calls": int(row[4]),
        "total_revenue_lkr": int(row[5]),
    }
