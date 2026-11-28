from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from gov_mcp_gateway.db.models import TrainBooking, TrainSchedule


async def search_train_schedules(
    session: AsyncSession,
    origin: str | None = None,
    destination: str | None = None,
) -> list[TrainSchedule]:
    stmt = select(TrainSchedule).order_by(TrainSchedule.departure_time)
    if origin:
        stmt = stmt.where(TrainSchedule.origin.ilike(f"%{origin.strip()}%"))
    if destination:
        stmt = stmt.where(TrainSchedule.destination.ilike(f"%{destination.strip()}%"))
    result = await session.scalars(stmt)
    return list(result)


async def get_train_schedule(session: AsyncSession, train_code: str) -> TrainSchedule | None:
    return await session.scalar(select(TrainSchedule).where(TrainSchedule.train_code == train_code))


async def decrement_train_seats(
    session: AsyncSession,
    schedule: TrainSchedule,
    seat_count: int,
) -> bool:
    stmt = (
        update(TrainSchedule)
        .where(
            TrainSchedule.train_code == schedule.train_code,
            TrainSchedule.available_seats >= seat_count,
        )
        .values(available_seats=TrainSchedule.available_seats - seat_count)
    )
    result = await session.execute(stmt)
    if (result.rowcount or 0) == 0:
        return False
    await session.refresh(schedule)
    return True


async def create_train_booking(
    session: AsyncSession,
    *,
    pnr: str,
    train_code: str,
    travel_date: str,
    passenger_name: str,
    passenger_id_hash: str,
    seat_count: int,
    total_fare_lkr: int,
    subject_id: str,
    actor_agent_id: str | None,
) -> TrainBooking:
    booking = TrainBooking(
        pnr=pnr,
        train_code=train_code,
        travel_date=travel_date,
        passenger_name=passenger_name,
        passenger_id_hash=passenger_id_hash,
        seat_count=seat_count,
        total_fare_lkr=total_fare_lkr,
        subject_id=subject_id,
        actor_agent_id=actor_agent_id,
    )
    session.add(booking)
    await session.flush()
    return booking


async def list_train_bookings(session: AsyncSession, limit: int = 50) -> list[TrainBooking]:
    result = await session.scalars(
        select(TrainBooking)
        .order_by(TrainBooking.created_at.desc(), TrainBooking.id.desc())
        .limit(limit)
    )
    return list(result)
