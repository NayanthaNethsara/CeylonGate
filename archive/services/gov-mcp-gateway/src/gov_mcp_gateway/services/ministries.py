import uuid
from typing import Any, NoReturn

from ceylongate_core import ActorContext
from sqlalchemy.ext.asyncio import AsyncSession

from gov_mcp_gateway.repositories import (
    create_train_booking,
    create_wildlife_permit,
    decrement_train_seats,
    get_immigration_record,
    get_park_block,
    get_train_schedule,
    list_park_blocks,
    search_train_schedules,
    update_park_block_status,
)
from gov_mcp_gateway.services.governance import (
    FREE_TIER_FEE_LKR,
    GovernanceError,
    SlidingWindowRateLimiter,
    compute_fee_lkr,
    default_rate_limiter,
    hash_identity,
    record_audit,
)


async def read_yala_status(session: AsyncSession, actor: ActorContext) -> list[dict[str, Any]]:
    blocks = await list_park_blocks(session)
    await record_audit(
        session,
        actor,
        action="read_yala_status",
        resource="gov://wildlife/yala/status",
        scope_used="mcp:read_wildlife",
        fee_lkr=FREE_TIER_FEE_LKR,
    )
    await session.commit()
    return [
        {
            "park_name": block.park_name,
            "block_code": block.block_code,
            "status": block.status,
            "reason": block.reason,
            "reopens_at": block.reopens_at,
            "updated_by": block.updated_by,
            "updated_at": block.updated_at.isoformat(),
        }
        for block in blocks
    ]


async def update_park_block(
    session: AsyncSession,
    actor: ActorContext,
    *,
    block_code: str,
    status: str,
    reason: str | None = None,
    reopens_at: str | None = None,
) -> dict[str, Any]:
    normalized_status = status.strip().upper()
    if normalized_status not in {"OPEN", "CLOSED"}:
        raise GovernanceError(400, "Status must be OPEN or CLOSED")

    block = await get_park_block(session, block_code)
    if block is None:
        raise GovernanceError(404, f"Park block {block_code} not found")

    updated = await update_park_block_status(
        session,
        block=block,
        status=normalized_status,
        reason=reason,
        reopens_at=reopens_at,
        updated_by=actor.actor_agent_id or actor.subject,
    )
    await record_audit(
        session,
        actor,
        action="update_park_block_status",
        resource=f"wildlife:{updated.block_code}",
        scope_used="mcp:update_park_status",
        fee_lkr=FREE_TIER_FEE_LKR,
        detail=f"status={updated.status}",
    )
    await session.commit()
    return {
        "park_name": updated.park_name,
        "block_code": updated.block_code,
        "status": updated.status,
        "reason": updated.reason,
        "reopens_at": updated.reopens_at,
        "updated_by": updated.updated_by,
        "updated_at": updated.updated_at.isoformat(),
    }


async def _reject_with_audit(
    session: AsyncSession,
    actor: ActorContext,
    *,
    action: str,
    resource: str,
    scope_used: str,
    status_code: int,
    detail: str,
) -> NoReturn:
    await record_audit(
        session,
        actor,
        action=action,
        resource=resource,
        scope_used=scope_used,
        fee_lkr=FREE_TIER_FEE_LKR,
        status="DENIED",
        detail=detail,
    )
    await session.commit()
    raise GovernanceError(status_code, detail)


async def _enforce_rate_limit(
    session: AsyncSession,
    actor: ActorContext,
    *,
    limiter: SlidingWindowRateLimiter,
    bucket_key: str,
    action: str,
    resource: str,
    scope_used: str,
) -> None:
    try:
        limiter.check_and_record(bucket_key)
    except GovernanceError as exc:
        await _reject_with_audit(
            session,
            actor,
            action=action,
            resource=resource,
            scope_used=scope_used,
            status_code=exc.status_code,
            detail=exc.detail,
        )


async def issue_wildlife_permit(
    session: AsyncSession,
    actor: ActorContext,
    *,
    block_code: str,
    visit_date: str,
    visitor_name: str,
    visitor_id: str,
    visitor_count: int = 1,
    rate_limiter: SlidingWindowRateLimiter | None = None,
) -> dict[str, Any]:
    if visitor_count < 1:
        raise GovernanceError(400, "Visitor count must be at least 1")

    limiter = rate_limiter or default_rate_limiter
    visitor_hash = hash_identity(visitor_id)
    actor_key = actor.actor_agent_id or actor.subject

    await _enforce_rate_limit(
        session,
        actor,
        limiter=limiter,
        bucket_key=f"wildlife:{actor_key}:{visitor_hash}",
        action="issue_wildlife_permit",
        resource=f"wildlife:{block_code}",
        scope_used="mcp:issue_permit",
    )

    block = await get_park_block(session, block_code)
    if block is None:
        raise GovernanceError(404, f"Park block {block_code} not found")
    if block.status != "OPEN":
        reason_suffix = f": {block.reason}" if block.reason else ""
        await _reject_with_audit(
            session,
            actor,
            action="issue_wildlife_permit",
            resource=f"wildlife:{block_code}",
            scope_used="mcp:issue_permit",
            status_code=409,
            detail=f"Park block {block_code} is CLOSED{reason_suffix}",
        )

    permit_number = f"DWC-{uuid.uuid4().hex[:8].upper()}"
    fee_lkr = compute_fee_lkr(actor, is_billable=True)
    permit = await create_wildlife_permit(
        session,
        permit_number=permit_number,
        block_code=block_code,
        visit_date=visit_date,
        visitor_name=visitor_name,
        visitor_id_hash=visitor_hash,
        visitor_count=visitor_count,
        subject_id=actor.subject,
        actor_agent_id=actor.actor_agent_id,
    )
    await record_audit(
        session,
        actor,
        action="issue_wildlife_permit",
        resource=f"wildlife:{block_code}",
        scope_used="mcp:issue_permit",
        fee_lkr=fee_lkr,
        detail=f"permit={permit.permit_number}",
    )
    await session.commit()
    return {
        "permit_number": permit.permit_number,
        "block_code": permit.block_code,
        "visit_date": permit.visit_date,
        "visitor_name": permit.visitor_name,
        "visitor_id_hash": permit.visitor_id_hash,
        "visitor_count": permit.visitor_count,
        "fee_lkr": fee_lkr,
        "actor_type": actor.actor_type,
    }


async def search_trains(
    session: AsyncSession,
    actor: ActorContext,
    *,
    origin: str | None = None,
    destination: str | None = None,
) -> list[dict[str, Any]]:
    schedules = await search_train_schedules(session, origin=origin, destination=destination)
    await record_audit(
        session,
        actor,
        action="search_train_schedules",
        resource="railways:schedules",
        scope_used="mcp:read_trains",
        fee_lkr=FREE_TIER_FEE_LKR,
    )
    await session.commit()
    return [
        {
            "train_code": item.train_code,
            "train_name": item.train_name,
            "origin": item.origin,
            "destination": item.destination,
            "departure_time": item.departure_time,
            "arrival_time": item.arrival_time,
            "available_seats": item.available_seats,
            "fare_lkr": item.fare_lkr,
        }
        for item in schedules
    ]


async def book_train_seat(
    session: AsyncSession,
    actor: ActorContext,
    *,
    train_code: str,
    travel_date: str,
    passenger_name: str,
    passenger_id: str,
    seat_count: int = 1,
    rate_limiter: SlidingWindowRateLimiter | None = None,
) -> dict[str, Any]:
    if seat_count < 1:
        raise GovernanceError(400, "Seat count must be at least 1")

    limiter = rate_limiter or default_rate_limiter
    passenger_hash = hash_identity(passenger_id)
    actor_key = actor.actor_agent_id or actor.subject

    await _enforce_rate_limit(
        session,
        actor,
        limiter=limiter,
        bucket_key=f"train:{actor_key}:{passenger_hash}",
        action="book_train_seat",
        resource=f"railways:{train_code}",
        scope_used="mcp:book_train",
    )

    schedule = await get_train_schedule(session, train_code)
    if schedule is None:
        raise GovernanceError(404, f"Train {train_code} not found")
    if schedule.available_seats < seat_count:
        await _reject_with_audit(
            session,
            actor,
            action="book_train_seat",
            resource=f"railways:{train_code}",
            scope_used="mcp:book_train",
            status_code=409,
            detail=f"Train {train_code} only has {schedule.available_seats} seats available",
        )

    decremented = await decrement_train_seats(session, schedule, seat_count)
    if not decremented:
        await session.refresh(schedule)
        await _reject_with_audit(
            session,
            actor,
            action="book_train_seat",
            resource=f"railways:{train_code}",
            scope_used="mcp:book_train",
            status_code=409,
            detail=f"Train {train_code} only has {schedule.available_seats} seats available",
        )
    pnr = f"SLR-{uuid.uuid4().hex[:8].upper()}"
    total_fare_lkr = schedule.fare_lkr * seat_count
    fee_lkr = compute_fee_lkr(actor, is_billable=True)
    booking = await create_train_booking(
        session,
        pnr=pnr,
        train_code=schedule.train_code,
        travel_date=travel_date,
        passenger_name=passenger_name,
        passenger_id_hash=passenger_hash,
        seat_count=seat_count,
        total_fare_lkr=total_fare_lkr,
        subject_id=actor.subject,
        actor_agent_id=actor.actor_agent_id,
    )
    await record_audit(
        session,
        actor,
        action="book_train_seat",
        resource=f"railways:{schedule.train_code}",
        scope_used="mcp:book_train",
        fee_lkr=fee_lkr,
        detail=f"pnr={booking.pnr}",
    )
    await session.commit()
    return {
        "pnr": booking.pnr,
        "train_code": booking.train_code,
        "travel_date": booking.travel_date,
        "passenger_name": booking.passenger_name,
        "passenger_id_hash": booking.passenger_id_hash,
        "seat_count": booking.seat_count,
        "total_fare_lkr": booking.total_fare_lkr,
        "remaining_seats": schedule.available_seats,
        "fee_lkr": fee_lkr,
        "actor_type": actor.actor_type,
    }


async def check_eta_status(
    session: AsyncSession,
    actor: ActorContext,
    *,
    passport_number: str,
) -> dict[str, Any]:
    normalized_passport = passport_number.strip().upper()
    record = await get_immigration_record(session, normalized_passport)
    eta_status = record.eta_status if record is not None else "NOT_FOUND"
    await record_audit(
        session,
        actor,
        action="check_eta_status",
        resource=f"immigration:{hash_identity(normalized_passport)}",
        scope_used="mcp:check_eta",
        fee_lkr=FREE_TIER_FEE_LKR,
        detail=f"eta={eta_status}",
    )
    await session.commit()
    if record is None:
        return {
            "passport_number": normalized_passport,
            "found": False,
            "eligible": False,
            "eta_status": "NOT_FOUND",
            "valid_until": None,
            "notes": "No active ETA record found",
        }
    return {
        "passport_number": record.passport_number,
        "found": True,
        "eligible": record.eta_status == "VALID",
        "eta_status": record.eta_status,
        "valid_until": record.valid_until,
        "notes": record.notes,
    }
