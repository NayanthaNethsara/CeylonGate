from typing import Annotated, Any

from ceylongate_core import ActorContext, get_settings
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from gov_mcp_gateway.auth import require_auth
from gov_mcp_gateway.db import get_db_session
from gov_mcp_gateway.repositories import (
    get_governance_metrics,
    list_audit_logs,
    list_train_bookings,
    list_wildlife_permits,
)

router = APIRouter(prefix="/api", tags=["governance"])
_audit_auth = require_auth(
    required_scopes=("gov:read_audit",),
    expected_audience=get_settings().wso2_internal_audience,
)


@router.get("/audit")
async def read_audit_logs(
    _actor: Annotated[ActorContext, Depends(_audit_auth)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    limit: int = Query(default=50, ge=1, le=200),
) -> list[dict[str, Any]]:
    entries = await list_audit_logs(session, limit=limit)
    return [
        {
            "id": entry.id,
            "timestamp": entry.timestamp.isoformat(),
            "subject": entry.subject,
            "actor_agent_id": entry.actor_agent_id,
            "actor_type": entry.actor_type,
            "client_id": entry.client_id,
            "action": entry.action,
            "resource": entry.resource,
            "scope_used": entry.scope_used,
            "fee_lkr": entry.fee_lkr,
            "status": entry.status,
            "detail": entry.detail,
        }
        for entry in entries
    ]


@router.get("/metrics")
async def read_governance_metrics(
    _actor: Annotated[ActorContext, Depends(_audit_auth)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> dict[str, int]:
    return await get_governance_metrics(session)


@router.get("/records/bookings")
async def read_issued_bookings(
    _actor: Annotated[ActorContext, Depends(_audit_auth)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    limit: int = Query(default=25, ge=1, le=100),
) -> dict[str, list[dict[str, Any]]]:
    permits = await list_wildlife_permits(session, limit=limit)
    bookings = await list_train_bookings(session, limit=limit)
    return {
        "permits": [
            {
                "permit_number": permit.permit_number,
                "block_code": permit.block_code,
                "visit_date": permit.visit_date,
                "visitor_name": permit.visitor_name,
                "visitor_id_hash": permit.visitor_id_hash,
                "visitor_count": permit.visitor_count,
                "subject_id": permit.subject_id,
                "actor_agent_id": permit.actor_agent_id,
                "created_at": permit.created_at.isoformat(),
            }
            for permit in permits
        ],
        "train_bookings": [
            {
                "pnr": booking.pnr,
                "train_code": booking.train_code,
                "travel_date": booking.travel_date,
                "passenger_name": booking.passenger_name,
                "passenger_id_hash": booking.passenger_id_hash,
                "seat_count": booking.seat_count,
                "total_fare_lkr": booking.total_fare_lkr,
                "subject_id": booking.subject_id,
                "actor_agent_id": booking.actor_agent_id,
                "created_at": booking.created_at.isoformat(),
            }
            for booking in bookings
        ],
    }
