import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from gov_mcp_gateway.db.models import ImmigrationRecord, ParkBlock, TrainSchedule
from gov_mcp_gateway.db.session import close_db, init_db, open_session


async def seed_database(session: AsyncSession) -> None:
    existing_blocks = set(await session.scalars(select(ParkBlock.block_code)))
    seed_blocks = [
        ParkBlock(
            park_name="Yala National Park",
            block_code="Yala-1",
            status="OPEN",
            updated_by="system-seed",
        ),
        ParkBlock(
            park_name="Yala National Park",
            block_code="Yala-2",
            status="OPEN",
            updated_by="system-seed",
        ),
        ParkBlock(
            park_name="Yala National Park",
            block_code="Yala-5",
            status="OPEN",
            updated_by="system-seed",
        ),
    ]
    for block in seed_blocks:
        if block.block_code not in existing_blocks:
            session.add(block)

    existing_trains = set(await session.scalars(select(TrainSchedule.train_code)))
    seed_trains = [
        TrainSchedule(
            train_code="SLR-1005",
            train_name="Podi Menike",
            origin="Kandy",
            destination="Ella",
            departure_time="08:47",
            arrival_time="15:15",
            available_seats=24,
            fare_lkr=3000,
        ),
        TrainSchedule(
            train_code="SLR-1007",
            train_name="Ella Odyssey",
            origin="Kandy",
            destination="Ella",
            departure_time="08:00",
            arrival_time="14:40",
            available_seats=18,
            fare_lkr=5000,
        ),
    ]
    for train in seed_trains:
        if train.train_code not in existing_trains:
            session.add(train)

    existing_passports = set(await session.scalars(select(ImmigrationRecord.passport_number)))
    seed_records = [
        ImmigrationRecord(
            passport_number="GB9948210",
            nationality="UK",
            holder_name="Alice Sterling",
            eta_status="VALID",
            valid_until="2027-01-15",
            notes="Tourist ETA active (30-day stay)",
        ),
        ImmigrationRecord(
            passport_number="DE4410922",
            nationality="Germany",
            holder_name="Lukas Weber",
            eta_status="EXPIRED",
            valid_until="2026-10-01",
            notes="ETA expired; renewal required before entry",
        ),
    ]
    for record in seed_records:
        if record.passport_number not in existing_passports:
            session.add(record)

    await session.commit()


async def run_seed() -> None:
    await init_db()
    try:
        async with open_session() as session:
            await seed_database(session)
    finally:
        await close_db()


if __name__ == "__main__":
    asyncio.run(run_seed())
