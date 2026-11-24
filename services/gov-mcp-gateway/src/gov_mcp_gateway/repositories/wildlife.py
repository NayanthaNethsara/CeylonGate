from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from gov_mcp_gateway.db.models import ParkBlock, WildlifePermit


async def list_park_blocks(session: AsyncSession) -> list[ParkBlock]:
    result = await session.scalars(select(ParkBlock).order_by(ParkBlock.block_code))
    return list(result)


async def get_park_block(session: AsyncSession, block_code: str) -> ParkBlock | None:
    return await session.scalar(select(ParkBlock).where(ParkBlock.block_code == block_code))


async def update_park_block_status(
    session: AsyncSession,
    block: ParkBlock,
    status: str,
    reason: str | None,
    reopens_at: str | None,
    updated_by: str,
) -> ParkBlock:
    block.status = status
    block.reason = reason
    block.reopens_at = reopens_at
    block.updated_by = updated_by
    block.updated_at = datetime.now(UTC)
    await session.flush()
    return block


async def create_wildlife_permit(
    session: AsyncSession,
    *,
    permit_number: str,
    block_code: str,
    visit_date: str,
    visitor_name: str,
    visitor_id_hash: str,
    visitor_count: int,
    subject_id: str,
    actor_agent_id: str | None,
) -> WildlifePermit:
    permit = WildlifePermit(
        permit_number=permit_number,
        block_code=block_code,
        visit_date=visit_date,
        visitor_name=visitor_name,
        visitor_id_hash=visitor_id_hash,
        visitor_count=visitor_count,
        subject_id=subject_id,
        actor_agent_id=actor_agent_id,
    )
    session.add(permit)
    await session.flush()
    return permit


async def list_wildlife_permits(session: AsyncSession, limit: int = 50) -> list[WildlifePermit]:
    result = await session.scalars(
        select(WildlifePermit)
        .order_by(WildlifePermit.created_at.desc(), WildlifePermit.id.desc())
        .limit(limit)
    )
    return list(result)
