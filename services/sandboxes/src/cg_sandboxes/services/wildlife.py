from datetime import date, time
from typing import Literal

from cg_common.errors import CGError
from cg_common.quota import Allocation
from sqlalchemy.ext.asyncio import AsyncSession

from cg_sandboxes import common
from cg_sandboxes.common import (
    available,
    departure_at,
    ensure_capacity,
    quota_policy,
    reference,
)
from cg_sandboxes.models import Block, GroupRequest, Permit, Refund, Slot
from cg_sandboxes.repositories import WildlifeRepository
from cg_sandboxes.schemas.wildlife import (
    AffectedPermits,
    BlockOut,
    BlockStatusIn,
    GroupDecisionIn,
    GroupRequestIn,
    GroupRequestOut,
    ParkOut,
    PermitDetailOut,
    PermitIn,
    PermitListItem,
    PermitOut,
    PermitRescheduleIn,
    RefundDecisionIn,
    RefundIn,
    RefundOut,
    SlotOut,
)

SESSION_START = {"morning": time(6, 0), "afternoon": time(14, 30)}


def status_on(block: Block, day: date) -> Literal["open", "closed"]:
    if block.status != "closed":
        return "open"
    starts_ok = block.closed_from is None or block.closed_from <= day
    ends_ok = block.closed_to is None or day <= block.closed_to
    return "closed" if starts_ok and ends_ok else "open"


def _block_out(block: Block, day: date) -> BlockOut:
    return BlockOut(
        block_id=block.block_id,
        park_id=block.park_id,
        name=block.name,
        status=status_on(block, day),
        closed_from=block.closed_from,
        closed_to=block.closed_to,
        reason=block.reason,
    )


def _allocation(slot: Slot) -> Allocation:
    return Allocation(slot.capacity, slot.citizen_quota, slot.booked_partner, slot.booked_citizen)


def _slot_out(slot: Slot, block: Block, release_hours: int) -> SlotOut:
    departure = departure_at(slot.date, SESSION_START[slot.session])
    allocation = _allocation(slot)
    return SlotOut(
        slot_id=slot.slot_id,
        block_id=block.block_id,
        block_name=block.name,
        block_status=status_on(block, slot.date),
        date=slot.date,
        session=slot.session,
        capacity=slot.capacity,
        citizen_quota=slot.citizen_quota,
        booked_partner=slot.booked_partner,
        booked_citizen=slot.booked_citizen,
        available_partner=available(allocation, "partner", departure, release_hours),
        available_citizen=available(allocation, "citizen", departure, release_hours),
    )


async def _issue_permit(session: AsyncSession, body: PermitIn) -> Permit:
    repo = WildlifeRepository(session)
    if body.idempotency_key:
        existing = await repo.get_permit_by_idempotency_key(body.idempotency_key)
        if existing is not None:
            if (
                existing.slot_id,
                existing.pax,
                existing.channel,
                list(existing.traveller_ids or []),
            ) != (body.slot_id, body.pax, body.channel, body.travellers):
                raise CGError(
                    "CONFLICT", "Idempotency key already used with different permit details"
                )
            return existing
    slot = await repo.get_slot_for_update(body.slot_id)
    if slot is None:
        raise CGError("NOT_FOUND", f"Slot {body.slot_id} not found")
    block = await repo.get_block(slot.block_id)
    if status_on(block, slot.date) == "closed":
        raise CGError("BLOCK_CLOSED", f"{block.name} is closed on {slot.date.isoformat()}")
    ensure_capacity(
        _allocation(slot),
        body.channel,
        departure_at(slot.date, SESSION_START[slot.session]),
        1,
        (await quota_policy(session)).release_hours,
    )
    if body.channel == "partner":
        slot.booked_partner += 1
    else:
        slot.booked_citizen += 1
    park = await repo.get_park(block.park_id)
    if park is not None:
        ticket_fee = (
            park.entry_fee_citizen_lkr if body.channel == "citizen" else park.entry_fee_foreign_lkr
        )
        fee_lkr = park.jeep_fee_lkr + body.pax * ticket_fee
    else:
        fee_lkr = 0
    number = block.name.split()[-1]
    permit = Permit(
        permit_no=reference(f"YL-B{number}"),
        slot_id=slot.slot_id,
        pax=body.pax,
        fee_lkr=fee_lkr,
        traveller_ids=body.travellers,
        channel=body.channel,
        idempotency_key=body.idempotency_key,
    )
    repo.add_permit(permit)
    return permit


async def _release_permit(session: AsyncSession, permit_no: str, status: str) -> Permit:
    repo = WildlifeRepository(session)
    permit = await repo.get_permit(permit_no)
    if permit is None:
        raise CGError("NOT_FOUND", f"Permit {permit_no} not found")
    if permit.status == "issued":
        slot = await repo.get_slot(permit.slot_id)
        assert slot is not None
        if permit.channel == "partner":
            slot.booked_partner -= 1
        else:
            slot.booked_citizen -= 1
        permit.status = status
    return permit


async def list_parks_summary(
    session: AsyncSession,
) -> list[ParkOut]:
    repo = WildlifeRepository(session)
    day = common.now_colombo().date()
    parks = await repo.list_parks()
    blocks = await repo.list_blocks()
    out: list[ParkOut] = []
    for park in parks:
        park_blocks = [b for b in blocks if b.park_id == park.park_id]
        open_count = sum(1 for b in park_blocks if status_on(b, day) == "open")
        out.append(
            ParkOut(
                park_id=park.park_id,
                name=park.name,
                district=park.district,
                entry_fee_citizen_lkr=park.entry_fee_citizen_lkr,
                entry_fee_foreign_lkr=park.entry_fee_foreign_lkr,
                jeep_fee_lkr=park.jeep_fee_lkr,
                highlights=list(park.highlights or []),
                blocks_open=open_count,
                blocks_total=len(park_blocks),
            )
        )
    return out


async def get_park_status(
    session: AsyncSession,
    park: str,
    day: date | None = None,
) -> list[BlockOut]:
    target_day = day or common.now_colombo().date()
    blocks = await WildlifeRepository(session).list_blocks(park_id=park)
    return [_block_out(block, target_day) for block in blocks]


async def update_block_status(
    session: AsyncSession,
    block_id: str,
    body: BlockStatusIn,
) -> BlockOut:
    repo = WildlifeRepository(session)
    block = await repo.get_block(block_id)
    now = common.now_colombo()
    block.status = body.status
    block.closed_from = body.closed_from if body.status == "closed" else None
    block.closed_to = body.closed_to if body.status == "closed" else None
    block.reason = body.reason if body.status == "closed" else None
    block.updated_at = now
    await repo.commit()
    return _block_out(block, body.closed_from or now.date())


async def list_slots(
    session: AsyncSession,
    *,
    park: str = "yala",
    day: date | None = None,
    block: str | None = None,
) -> list[SlotOut]:
    rows = await WildlifeRepository(session).search_slots(park, day, block)
    release_hours = (await quota_policy(session)).release_hours
    return [_slot_out(slot, block_row, release_hours) for slot, block_row in rows]


async def issue_and_commit_permit(session: AsyncSession, body: PermitIn) -> PermitOut:
    permit = await _issue_permit(session, body)
    await WildlifeRepository(session).commit()
    return PermitOut.model_validate(permit, from_attributes=True)


async def list_permits(
    session: AsyncSession, status: str | None = None, limit: int = 100
) -> list[PermitListItem]:
    rows = await WildlifeRepository(session).list_permits(status=status, limit=limit)
    return [
        PermitListItem(
            permit_no=row.permit_no,
            slot_id=row.slot_id,
            pax=row.pax,
            fee_lkr=row.fee_lkr,
            channel=row.channel,
            status=row.status,
            group_request=bool(row.traveller_ids and str(row.traveller_ids[0]).startswith("GRP-")),
            created_at=row.created_at,
        )
        for row in rows
    ]


async def get_affected_permits(
    session: AsyncSession, block: str, date_from: date, date_to: date
) -> AffectedPermits:
    permits = await WildlifeRepository(session).list_affected_permits(block, date_from, date_to)
    partner = sum(1 for permit in permits if permit.channel == "partner")
    return AffectedPermits(
        total=len(permits),
        partner=partner,
        citizen=len(permits) - partner,
        permit_nos=[permit.permit_no for permit in permits],
    )


async def get_permit_detail(session: AsyncSession, permit_no: str) -> PermitDetailOut:
    repo = WildlifeRepository(session)
    permit = await repo.get_permit(permit_no)
    if permit is None:
        raise CGError("NOT_FOUND", f"Permit {permit_no} not found")
    slot = await repo.get_slot(permit.slot_id)
    assert slot is not None
    block = await repo.get_block(slot.block_id)
    park = await repo.get_park(block.park_id)
    return PermitDetailOut(
        permit_no=permit.permit_no,
        slot_id=permit.slot_id,
        park_id=block.park_id,
        park_name=park.name if park else block.park_id,
        block_id=block.block_id,
        block_name=block.name,
        block_status=status_on(block, slot.date),
        date=slot.date,
        session=slot.session,
        pax=permit.pax,
        fee_lkr=permit.fee_lkr,
        rescheduled_from=permit.rescheduled_from,
        channel=permit.channel,
        status=permit.status,
    )


async def reschedule_permit_slot(
    session: AsyncSession, permit_no: str, body: PermitRescheduleIn
) -> PermitDetailOut:
    repo = WildlifeRepository(session)
    permit = await repo.get_permit(permit_no)
    if permit is None:
        raise CGError("NOT_FOUND", f"Permit {permit_no} not found")
    if permit.status != "issued":
        raise CGError(
            "CONFLICT", f"Permit {permit_no} is {permit.status} and cannot be rescheduled"
        )
    if body.new_slot_id == permit.slot_id:
        raise CGError("VALIDATION_ERROR", "new_slot_id must differ from current slot_id")
    old_slot = await repo.get_slot_for_update(permit.slot_id)
    new_slot = await repo.get_slot_for_update(body.new_slot_id)
    if new_slot is None:
        raise CGError("NOT_FOUND", f"Slot {body.new_slot_id} not found")
    new_block = await repo.get_block(new_slot.block_id)
    if status_on(new_block, new_slot.date) == "closed":
        raise CGError("BLOCK_CLOSED", f"{new_block.name} is closed on {new_slot.date.isoformat()}")
    ensure_capacity(
        _allocation(new_slot),
        permit.channel,
        departure_at(new_slot.date, SESSION_START[new_slot.session]),
        1,
        (await quota_policy(session)).release_hours,
    )
    if old_slot is not None:
        if permit.channel == "partner":
            old_slot.booked_partner = max(0, old_slot.booked_partner - 1)
        else:
            old_slot.booked_citizen = max(0, old_slot.booked_citizen - 1)
    if permit.channel == "partner":
        new_slot.booked_partner += 1
    else:
        new_slot.booked_citizen += 1
    permit.rescheduled_from = permit.slot_id
    permit.slot_id = new_slot.slot_id
    await repo.commit()
    return await get_permit_detail(session, permit_no)


async def cancel_permit_by_no(session: AsyncSession, permit_no: str) -> PermitOut:
    permit = await _release_permit(session, permit_no, "cancelled")
    await WildlifeRepository(session).commit()
    return PermitOut.model_validate(permit, from_attributes=True)


async def submit_group_request(session: AsyncSession, body: GroupRequestIn) -> GroupRequestOut:
    repo = WildlifeRepository(session)
    await repo.get_block(body.block_id)
    request = GroupRequest(
        request_id=reference("GRP"),
        block_id=body.block_id,
        date=body.date,
        jeeps=body.jeeps,
        start_time=body.start_time,
        permit_nos=[],
    )
    repo.add_group_request(request)
    await repo.commit()
    return GroupRequestOut.model_validate(request, from_attributes=True)


async def get_group_request(session: AsyncSession, request_id: str) -> GroupRequestOut:
    request = await WildlifeRepository(session).get_group_request(request_id)
    if request is None:
        raise CGError("NOT_FOUND", f"Group request {request_id} not found")
    return GroupRequestOut.model_validate(request, from_attributes=True)


async def decide_group_request_action(
    session: AsyncSession, request_id: str, body: GroupDecisionIn
) -> GroupRequestOut:
    repo = WildlifeRepository(session)
    request = await repo.get_group_request(request_id)
    if request is None:
        raise CGError("NOT_FOUND", f"Group request {request_id} not found")
    if body.decided_start_time:
        request.decided_start_time = body.decided_start_time
    request.status = body.status
    if body.status in ("approved", "accepted") and not request.permit_nos:
        session_name = (
            "morning"
            if (request.decided_start_time or request.start_time) < time(12)
            else "afternoon"
        )
        slot_id = f"{request.block_id}-{request.date.isoformat()}-{session_name}"
        permits = [
            await _issue_permit(
                session,
                PermitIn(
                    slot_id=slot_id, pax=6, travellers=[request.request_id], channel="partner"
                ),
            )
            for _ in range(request.jeeps)
        ]
        request.permit_nos = [permit.permit_no for permit in permits]
    await repo.commit()
    return GroupRequestOut.model_validate(request, from_attributes=True)


def _refund_out(refund: Refund, block_id: str | None) -> RefundOut:
    return RefundOut(
        refund_id=refund.refund_id,
        permit_no=refund.permit_no,
        reason=refund.reason,
        status=refund.status,
        approved_by=refund.approved_by,
        block_id=block_id,
    )


async def list_refund_records(session: AsyncSession, status: str | None = None) -> list[RefundOut]:
    rows = await WildlifeRepository(session).list_refunds(status=status)
    return [_refund_out(refund, block_id) for refund, block_id in rows]


async def get_refund_record(session: AsyncSession, refund_id: str) -> RefundOut:
    repo = WildlifeRepository(session)
    refund = await repo.get_refund(refund_id)
    if refund is None:
        raise CGError("NOT_FOUND", f"Refund {refund_id} not found")
    return _refund_out(refund, await repo.refund_block(refund))


async def create_refund_record(session: AsyncSession, body: RefundIn) -> RefundOut:
    repo = WildlifeRepository(session)
    permit = await repo.get_permit(body.permit_no)
    if permit is None:
        raise CGError("NOT_FOUND", f"Permit {body.permit_no} not found")
    slot = await repo.get_slot(permit.slot_id)
    closed = slot is not None and status_on(await repo.get_block(slot.block_id), slot.date)
    if permit.status != "issued" or closed != "closed":
        raise CGError("CONFLICT", "Closure refunds are only for issued permits on a closed block")
    refund = Refund(refund_id=reference("RF"), permit_no=body.permit_no, reason=body.reason)
    repo.add_refund(refund)
    await repo.commit()
    return _refund_out(refund, slot.block_id if slot else None)


async def decide_refund_record(
    session: AsyncSession, refund_id: str, body: RefundDecisionIn
) -> RefundOut:
    repo = WildlifeRepository(session)
    refund = await repo.get_refund(refund_id)
    if refund is None:
        raise CGError("NOT_FOUND", f"Refund {refund_id} not found")
    if refund.status != "pending":
        raise CGError("CONFLICT", f"This refund is already {refund.status}")
    if body.status == "approved":
        await _release_permit(session, refund.permit_no, "refunded")
    refund.status = body.status
    refund.approved_by = body.approved_by
    await repo.commit()
    return _refund_out(refund, await repo.refund_block(refund))
