"""The assistant's work while the citizen is away.

When something an officer did needs the citizen (a warden's counter-offer, a park closure or a
train cancellation that hits their booking), the assistant prepares the next step in their chat
as ready choices, and sends a message. It fills in what it knows (the permit, the date, an open
block with room) and leaves the decision to the citizen: nothing changes until they tap Confirm
on one choice, and the other choices are withdrawn when they do.

When the officer undoes it before the citizen acts (the block reopens, the train runs again),
the request closes as lifted, the choices are withdrawn and the citizen is told their booking
stands. A late train or a new timetable leaves the booking standing too: the citizen gets a
note and a message, with nothing to choose.

Rules pick the choices, not the model, so this works when the model is down and the same
update always gives the same choices.
"""

import logging
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from cg_portal.citizen_ai.notifications import add_notification
from cg_portal.citizen_ai.persistence import store
from cg_portal.citizen_ai.requests import (
    CLOSED_STATES,
    GROUP_PERMIT,
    LIFTED,
    PARK_CLOSURE,
    TRAIN_CANCELLED,
    apply_update,
    booking_notice,
    counter_officer,
    list_requests,
    note_text,
    open_request,
    post_chat_note,
    post_note_to_latest_chat,
    request_by_ref,
    sms_text,
    tell_counter_officer,
)
from cg_portal.clients import gateway
from cg_portal.models import CitizenTask

logger = logging.getLogger(__name__)


async def _language(owner_ref: str, *, db: AsyncSession | None = None) -> str:
    memory = await store.get_or_create_memory(owner_ref, db=db)
    return memory.preferred_language or "en"


async def _alternative_slot(slot_id: str, on_date: str, units: int) -> dict[str, Any] | None:
    """An open block in the same park, same day and session, with room for the party."""
    park, _, rest = slot_id.partition("-")
    session = rest.rsplit("-", 1)[-1]
    try:
        slots = await gateway(
            "GET", "/internal/wildlife/slots", params={"park": park, "date": on_date}
        )
    except Exception:
        logger.warning("slots for %s on %s unavailable; offering a refund only", park, on_date)
        return None
    if not isinstance(slots, list):
        return None
    fitting = [
        slot
        for slot in slots
        if slot.get("block_status") == "open"
        and slot.get("slot_id") != slot_id
        and int(slot.get("available_citizen", 0)) >= units
    ]
    fitting.sort(key=lambda slot: (slot.get("session") != session, -slot["available_citizen"]))
    return fitting[0] if fitting else None


async def prepare_disruption(session: AsyncSession, data: dict[str, Any]) -> CitizenTask:
    """A closure or cancellation hit one of the citizen's bookings: open a request that waits
    on them, put the choices in their chat, and message them."""
    owner_ref = data["user_ref"]
    language = await _language(owner_ref, db=session)
    railways = data["service"] == "railways"
    kind = TRAIN_CANCELLED if railways else PARK_CLOSURE
    ref = data["ref"]
    title = (
        f"Train {data['target']} cancelled: booking {ref}"
        if railways
        else f"Park closure: safari permit {ref}"
    )
    chat_id = await store.chat_for_background(owner_ref, language, title, db=session)

    choices = []
    alternative = None
    if railways:
        choices.append(
            await store.create_pending_for(
                owner_ref,
                chat_id,
                "railways.cancel_booking",
                {"booking_id": data["booking_id"]},
                f"Cancel train booking {ref} for a full refund",
                db=session,
            )
        )
    else:
        alternative = await _alternative_slot(
            data["target"], data["service_date"], int(data.get("units") or 1)
        )
        if alternative is not None:
            choices.append(
                await store.create_pending_for(
                    owner_ref,
                    chat_id,
                    "wildlife.reschedule_permit",
                    {"permit_no": ref, "new_slot_id": alternative["slot_id"]},
                    f"Move permit {ref} to {alternative['block_name']}, "
                    f"{data['service_date']} {alternative['session']}",
                    db=session,
                )
            )
        choices.append(
            await store.create_pending_for(
                owner_ref,
                chat_id,
                "wildlife.refund",
                {"permit_no": ref, "reason": "Block closure"},
                f"Refund permit {ref} (block closed)",
                db=session,
            )
        )

    task = await open_request(
        owner_ref=owner_ref,
        kind=kind,
        external_ref=f"{data['booking_id']}:{data['service_date']}",
        title=title,
        detail={
            "booking_id": data["booking_id"],
            "permit_no": ref,
            "target": data["target"],
            "date": data["service_date"],
            "reason": data.get("reason") or "",
            "alternative_slot": alternative["slot_id"] if alternative else None,
            "choices": [choice.id for choice in choices],
            **counter_officer(data.get("assisted_by")),
        },
        state="input-required",
        session_id=chat_id,
        language=language,
        unread=True,
        db=session,
    )
    tell_counter_officer(session, task)
    add_notification(
        session,
        owner_ref,
        "booking.disrupted",
        title,
        note_text(task) or title,
        ref_id=ref,
        sms=sms_text(task),
    )
    return task


async def tell_booking_notice(session: AsyncSession, data: dict[str, Any]) -> None:
    """A train the citizen holds a seat on runs late or has a new timetable. The booking stands,
    so there is nothing to choose: a note in their latest chat and a message."""
    owner_ref = data["user_ref"]
    language = await _language(owner_ref, db=session)
    retimed = data.get("action") == "retime_train"
    text, sms = booking_notice("retime" if retimed else "delay", language, data)
    subject = (
        f"New timetable for train {data['target']}"
        if retimed
        else f"Train {data['target']} on {data['service_date']} is running late"
    )
    await post_note_to_latest_chat(owner_ref, text, db=session)
    add_notification(
        session,
        owner_ref,
        "booking.retimed" if retimed else "booking.delayed",
        subject,
        text,
        ref_id=data.get("ref"),
        sms=sms,
    )


async def lift_disruption(session: AsyncSession, data: dict[str, Any]) -> CitizenTask | None:
    """The officer undid a closure or cancellation. If the citizen had not acted on it yet,
    close the request as lifted, withdraw the choices and tell them their booking stands. A
    citizen who already moved, cancelled or asked for a refund keeps what they chose."""
    kind = TRAIN_CANCELLED if data["service"] == "railways" else PARK_CLOSURE
    external_ref = f"{data['booking_id']}:{data['service_date']}"
    task = await request_by_ref(kind, external_ref, db=session)
    if task is None or task.state in CLOSED_STATES:
        return None
    lifted = await apply_update(
        kind=kind,
        external_ref=external_ref,
        state=LIFTED,
        status_message="Lifted by the officer; the booking stands",
        db=session,
    )
    if lifted is None:
        return None
    text = note_text(lifted) or lifted.title
    add_notification(
        session,
        lifted.user_ref,
        "booking.restored",
        f"No longer affected: {lifted.title}",
        text,
        ref_id=data.get("ref"),
        sms=sms_text(lifted),
    )
    return lifted


async def prepare_counter_offer(
    owner_ref: str, task: CitizenTask, *, session: AsyncSession | None = None
) -> None:
    """The warden offered another start time: put Accept and Decline in the citizen's chat."""
    if task.kind != GROUP_PERMIT or task.state != "input-required":
        return
    if (task.detail or {}).get("choices"):
        return
    had_session = bool(task.origin_session_id)
    start = (task.detail or {}).get("start_time") or "the offered time"
    chat_id = task.origin_session_id or await store.chat_for_background(
        owner_ref, task.language, task.title, db=session
    )
    choices = [
        await store.create_pending_for(
            owner_ref,
            chat_id,
            "a2a.group_permit_reply",
            {"task_id": task.external_ref, "accept": accept},
            f"{'Accept' if accept else 'Decline'} the {start} start for {task.title}",
            db=session,
        )
        for accept in (True, False)
    ]
    updated = await apply_update(
        kind=task.kind,
        external_ref=task.external_ref,
        state=task.state,
        detail={"choices": [choice.id for choice in choices]},
        from_citizen=True,
        session_id=chat_id,
        db=session,
    )
    if not had_session and updated is not None:
        text = note_text(updated)
        if text:
            existing = await store.load_messages(chat_id, db=session)
            if not any(msg.role == "system" and msg.content == text for msg in existing):
                await post_chat_note(updated, text, db=session)


async def settle_booking(owner_ref: str, booking: str | None) -> None:
    """The citizen acted on a booking a closure or cancellation hit, by a prepared choice or any
    other way (the bookings page, the assistant): close the disruption and withdraw the choices
    left. `booking` is the gateway booking ID or the permit number or PNR."""
    if not booking:
        return
    for task in await list_requests(owner_ref, recently_closed_days=0):
        detail = task.detail or {}
        if task.kind in (PARK_CLOSURE, TRAIN_CANCELLED) and booking in (
            detail.get("booking_id"),
            detail.get("permit_no"),
        ):
            await apply_update(
                kind=task.kind, external_ref=task.external_ref, state="resolved", from_citizen=True
            )
