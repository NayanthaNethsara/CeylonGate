from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from gov_mcp_gateway.db.models import ImmigrationRecord


async def get_immigration_record(
    session: AsyncSession,
    passport_number: str,
) -> ImmigrationRecord | None:
    return await session.scalar(
        select(ImmigrationRecord).where(ImmigrationRecord.passport_number == passport_number)
    )
