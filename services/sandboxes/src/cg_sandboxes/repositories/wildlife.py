from datetime import date

from cg_common.errors import CGError
from sqlalchemy import case, select
from sqlalchemy.ext.asyncio import AsyncSession

from cg_sandboxes.models import Block, GroupRequest, Park, Permit, Refund, Slot


class WildlifeRepository:
    """Async SQLAlchemy ORM repository for parks, blocks, slots, permits, and refunds."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_parks(self) -> list[Park]:
        return list(await self.session.scalars(select(Park).order_by(Park.name)))

    async def get_park(self, park_id: str) -> Park | None:
        return await self.session.get(Park, park_id)

    async def list_blocks(self, park_id: str | None = None) -> list[Block]:
        query = select(Block).order_by(Block.block_id)
        if park_id is not None:
            query = query.where(Block.park_id == park_id)
        return list(await self.session.scalars(query))

    async def get_block(self, block_id: str) -> Block:
        block = await self.session.get(Block, block_id)
        if block is None:
            raise CGError("NOT_FOUND", f"Block {block_id} not found")
        return block

    async def search_slots(
        self, park_id: str, slot_date: date | None = None, block_id: str | None = None
    ) -> list[tuple[Slot, Block]]:
        query = select(Slot, Block).join(Block, Block.block_id == Slot.block_id)
        query = query.where(Block.park_id == park_id)
        if slot_date is not None:
            query = query.where(Slot.date == slot_date)
        if block_id is not None:
            query = query.where(Slot.block_id == block_id)
        session_order = case((Slot.session == "morning", 0), else_=1)
        rows = await self.session.execute(query.order_by(Slot.date, Slot.block_id, session_order))
        return [(slot, block) for slot, block in rows.all()]

    async def get_slot(self, slot_id: str) -> Slot | None:
        return await self.session.get(Slot, slot_id)

    async def get_slot_for_update(self, slot_id: str) -> Slot | None:
        return await self.session.scalar(
            select(Slot).where(Slot.slot_id == slot_id).with_for_update()
        )

    def add_permit(self, permit: Permit) -> None:
        self.session.add(permit)

    async def get_permit(self, permit_no: str) -> Permit | None:
        return await self.session.get(Permit, permit_no)

    async def get_permit_by_idempotency_key(self, idempotency_key: str) -> Permit | None:
        return await self.session.scalar(
            select(Permit).where(Permit.idempotency_key == idempotency_key)
        )

    async def list_permits(self, status: str | None = None, limit: int = 100) -> list[Permit]:
        query = select(Permit).order_by(Permit.created_at.desc()).limit(limit)
        if status is not None:
            query = (
                select(Permit)
                .where(Permit.status == status)
                .order_by(Permit.created_at.desc())
                .limit(limit)
            )
        return list(await self.session.scalars(query))

    async def list_affected_permits(
        self, block_id: str, date_from: date, date_to: date
    ) -> list[Permit]:
        rows = await self.session.scalars(
            select(Permit)
            .join(Slot, Slot.slot_id == Permit.slot_id)
            .where(
                Slot.block_id == block_id,
                Slot.date >= date_from,
                Slot.date <= date_to,
                Permit.status == "issued",
            )
        )
        return list(rows)

    def add_group_request(self, request: GroupRequest) -> None:
        self.session.add(request)

    async def get_group_request(self, request_id: str) -> GroupRequest | None:
        return await self.session.get(GroupRequest, request_id)

    async def list_refunds(self, status: str | None = None) -> list[tuple[Refund, str | None]]:
        """Refunds with the block of each refunded permit."""
        query = (
            select(Refund, Slot.block_id)
            .outerjoin(Permit, Permit.permit_no == Refund.permit_no)
            .outerjoin(Slot, Slot.slot_id == Permit.slot_id)
        )
        if status is not None:
            query = query.where(Refund.status == status)
        return [
            (refund, block_id) for refund, block_id in (await self.session.execute(query)).all()
        ]

    async def refund_block(self, refund: Refund) -> str | None:
        permit = await self.get_permit(refund.permit_no)
        slot = await self.get_slot(permit.slot_id) if permit else None
        return slot.block_id if slot else None

    def add_refund(self, refund: Refund) -> None:
        self.session.add(refund)

    async def get_refund(self, refund_id: str) -> Refund | None:
        return await self.session.get(Refund, refund_id)

    async def commit(self) -> None:
        await self.session.commit()
