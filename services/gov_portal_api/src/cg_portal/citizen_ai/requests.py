"""A citizen's requests that wait on someone else: group safari permits and closure refunds.

`portal.citizen_tasks` is the record the assistant reads every turn and the "My requests" list
shows. A request is opened when the citizen sends it and updated from the events the gateway
publishes when an officer acts (`cg_portal.jobs`). Each update the citizen should see is also
written into the chat the request came from, in the citizen's language.
"""

from datetime import UTC, datetime, timedelta
from typing import Any

from cg_common.ids import new_id
from sqlalchemy import or_, select, update

from cg_portal.db import get_database
from cg_portal.models import CitizenMessage, CitizenSession, CitizenTask, utcnow

GROUP_PERMIT = "group_permit"
REFUND = "refund"

CLOSED_STATES = {"completed", "rejected", "failed", "approved", "cancelled"}
WAITING_ON_CITIZEN = {"input-required"}
# Closed requests stay in the assistant's context and the list this long.
RECENTLY_CLOSED_DAYS = 14

_NOTES: dict[tuple[str, str], dict[str, str]] = {
    (GROUP_PERMIT, "working"): {
        "en": (
            "Your group safari request for {date} ({jeeps} jeeps) is with the wildlife warden. "
            "We will tell you here and by email when they reply."
        ),
        "si": (
            "{date} දින ජීප් {jeeps} සඳහා ඔබගේ කණ්ඩායම් සෆාරි ඉල්ලීම වනජීවී පාලක වෙත යොමු කර ඇත. "
            "ඔවුන් පිළිතුරු දුන් විට අපි මෙහි සහ ඊමේල් මගින් දන්වන්නෙමු."
        ),
        "ta": (
            "{date} அன்று {jeeps} ஜீப்புகளுக்கான உங்கள் குழு சஃபாரி கோரிக்கை வனவிலங்கு "
            "காப்பாளரிடம் உள்ளது. அவர்கள் பதிலளித்ததும் இங்கும் மின்னஞ்சலிலும் தெரிவிப்போம்."
        ),
    },
    (GROUP_PERMIT, "input-required"): {
        "en": (
            "The wildlife warden offers a {start_time} start for your group safari on {date}. "
            "Reply here to accept or decline."
        ),
        "si": (
            "{date} දින ඔබගේ කණ්ඩායම් සෆාරිය {start_time} ට ආරම්භ කිරීමට වනජීවී පාලක යෝජනා කරයි. "
            "පිළිගැනීමට හෝ ප්‍රතික්ෂේප කිරීමට මෙහි පිළිතුරු දෙන්න."
        ),
        "ta": (
            "{date} அன்று உங்கள் குழு சஃபாரியை {start_time} மணிக்குத் தொடங்க வனவிலங்கு "
            "காப்பாளர் முன்மொழிகிறார். ஏற்க அல்லது மறுக்க இங்கே பதிலளிக்கவும்."
        ),
    },
    (GROUP_PERMIT, "completed"): {
        "en": "Your group safari on {date} is approved. Permits: {permits}.",
        "si": "{date} දින ඔබගේ කණ්ඩායම් සෆාරිය අනුමත කර ඇත. බලපත්‍ර: {permits}.",
        "ta": "{date} அன்று உங்கள் குழு சஃபாரி அங்கீகரிக்கப்பட்டது. அனுமதிகள்: {permits}.",
    },
    (GROUP_PERMIT, "rejected"): {
        "en": "The wildlife warden could not approve your group safari on {date}.",
        "si": "{date} දින ඔබගේ කණ්ඩායම් සෆාරිය අනුමත කිරීමට වනජීවී පාලකට නොහැකි විය.",
        "ta": "{date} அன்று உங்கள் குழு சஃபாரியை வனவிலங்கு காப்பாளரால் அங்கீகரிக்க முடியவில்லை.",
    },
    (REFUND, "pending"): {
        "en": "Your refund request for permit {permit_no} is with the wildlife warden.",
        "si": "{permit_no} බලපත්‍රය සඳහා ඔබගේ මුදල් ආපසු ගෙවීමේ ඉල්ලීම වනජීවී පාලක වෙත යොමු කර ඇත.",
        "ta": "அனுமதி {permit_no} க்கான உங்கள் பணத்திரும்பப் பெறும் கோரிக்கை வனவிலங்கு காப்பாளரிடம் உள்ளது.",
    },
    (REFUND, "approved"): {
        "en": "Your refund for permit {permit_no} is approved.",
        "si": "{permit_no} බලපත්‍රය සඳහා ඔබගේ මුදල් ආපසු ගෙවීම අනුමත කර ඇත.",
        "ta": "அனுமதி {permit_no} க்கான உங்கள் பணத்திரும்பப் பெறுதல் அங்கீகரிக்கப்பட்டது.",
    },
    (REFUND, "rejected"): {
        "en": "Your refund for permit {permit_no} was not approved.",
        "si": "{permit_no} බලපත්‍රය සඳහා ඔබගේ මුදල් ආපසු ගෙවීම අනුමත කර නැත.",
        "ta": "அனுமதி {permit_no} க்கான உங்கள் பணத்திரும்பப் பெறுதல் அங்கீகரிக்கப்படவில்லை.",
    },
}


def waiting_on(state: str) -> str:
    if state in CLOSED_STATES:
        return "none"
    return "citizen" if state in WAITING_ON_CITIZEN else "officer"


def _aware(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def note_text(task: CitizenTask) -> str | None:
    """The chat note for the request's current state, in the citizen's language."""
    templates = _NOTES.get((task.kind, task.state))
    if templates is None:
        return None
    detail = task.detail or {}
    values = {
        "date": detail.get("date", ""),
        "jeeps": detail.get("jeeps", ""),
        "start_time": detail.get("start_time") or "",
        "permits": ", ".join(detail.get("permit_nos") or []) or "-",
        "permit_no": detail.get("permit_no", ""),
    }
    return templates.get(task.language, templates["en"]).format(**values)


async def _post_note(task: CitizenTask) -> None:
    """Write the note into the chat the request came from, or the citizen's latest chat."""
    text = note_text(task)
    if text is None:
        return
    async with get_database().session() as db:
        session_row = None
        if task.origin_session_id:
            session_row = await db.get(CitizenSession, task.origin_session_id)
        if session_row is None:
            session_row = await db.scalar(
                select(CitizenSession)
                .where(CitizenSession.user_ref == task.user_ref)
                .order_by(CitizenSession.last_seen_at.desc())
                .limit(1)
            )
        if session_row is None:
            return
        db.add(CitizenMessage(session_id=session_row.id, role="system", content=text))
        await db.commit()


async def open_request(
    *,
    owner_ref: str,
    kind: str,
    external_ref: str,
    title: str,
    detail: dict[str, Any],
    state: str,
    status_message: str = "",
    session_id: str | None = None,
    language: str = "en",
) -> CitizenTask:
    """Record a request the citizen just sent; note it in the chat it was sent from."""
    now = utcnow()
    async with get_database().session() as db:
        task = await db.scalar(
            select(CitizenTask).where(
                CitizenTask.kind == kind, CitizenTask.external_ref == external_ref
            )
        )
        if task is None:
            task = CitizenTask(
                id=new_id("creq"),
                user_ref=owner_ref,
                kind=kind,
                external_ref=external_ref,
                created_at=now,
            )
            db.add(task)
        task.title = title
        task.detail = {**(task.detail or {}), **detail}
        task.state = state
        task.waiting_on = waiting_on(state)
        task.status_message = status_message
        task.origin_session_id = session_id or task.origin_session_id
        task.language = language
        task.updated_at = now
        task.closed_at = now if state in CLOSED_STATES else None
        await db.commit()
    # Sent from a chat: say so there. Sent from a form: the request list shows it.
    if session_id:
        await _post_note(task)
    return task


async def apply_update(
    *,
    kind: str,
    external_ref: str,
    state: str,
    status_message: str = "",
    detail: dict[str, Any] | None = None,
    from_citizen: bool = False,
) -> CitizenTask | None:
    """Apply a change to a request. A change an officer made is marked unread and noted in the
    citizen's chat; the same state arriving again changes nothing."""
    now = utcnow()
    async with get_database().session() as db:
        task = await db.scalar(
            select(CitizenTask).where(
                CitizenTask.kind == kind, CitizenTask.external_ref == external_ref
            )
        )
        if task is None:
            return None
        new_detail = {**(task.detail or {}), **(detail or {})}
        if task.state == state and task.detail == new_detail:
            return task
        changed_state = task.state != state
        task.state = state
        task.waiting_on = waiting_on(state)
        task.detail = new_detail
        task.status_message = status_message or task.status_message
        task.updated_at = now
        task.closed_at = (task.closed_at or now) if state in CLOSED_STATES else None
        task.unread = task.unread or not from_citizen
        await db.commit()
    if changed_state and not from_citizen:
        await _post_note(task)
    return task


async def list_requests(
    owner_ref: str, *, recently_closed_days: int = RECENTLY_CLOSED_DAYS
) -> list[CitizenTask]:
    """Open requests and those closed recently, newest change first."""
    since = utcnow() - timedelta(days=recently_closed_days)
    async with get_database().session() as db:
        rows = await db.scalars(
            select(CitizenTask)
            .where(
                CitizenTask.user_ref == owner_ref,
                or_(CitizenTask.closed_at.is_(None), CitizenTask.closed_at >= since),
            )
            .order_by(CitizenTask.updated_at.desc())
        )
        return list(rows)


async def requests_by_ref(owner_ref: str, kind: str) -> dict[str, CitizenTask]:
    """Every request of one kind this citizen has, by its reference."""
    async with get_database().session() as db:
        rows = await db.scalars(
            select(CitizenTask).where(CitizenTask.user_ref == owner_ref, CitizenTask.kind == kind)
        )
        return {row.external_ref: row for row in rows}


async def find_request(owner_ref: str, ref: str) -> CitizenTask | None:
    """A request of this citizen by its reference (task ID, refund ID) or its own ID."""
    async with get_database().session() as db:
        return await db.scalar(
            select(CitizenTask).where(
                CitizenTask.user_ref == owner_ref,
                or_(CitizenTask.external_ref == ref, CitizenTask.id == ref),
            )
        )


async def mark_read(owner_ref: str) -> None:
    async with get_database().session() as db:
        await db.execute(
            update(CitizenTask)
            .where(CitizenTask.user_ref == owner_ref, CitizenTask.unread.is_(True))
            .values(unread=False)
        )
        await db.commit()


def request_view(task: CitizenTask) -> dict[str, Any]:
    return {
        "id": task.id,
        "kind": task.kind,
        "ref": task.external_ref,
        "title": task.title,
        "state": task.state,
        "waiting_on": task.waiting_on,
        "status_message": task.status_message,
        "detail": task.detail,
        "note": note_text(task),
        "unread": task.unread,
        "created_at": task.created_at,
        "updated_at": task.updated_at,
        "closed_at": task.closed_at,
    }


def format_requests(tasks: list[CitizenTask], now: datetime | None = None) -> str:
    """The requests block of the assistant's context: what is open, who it waits on, since when."""
    if not tasks:
        return "Requests: none open."
    moment = now or utcnow()
    lines = ["Requests (current record from the government systems; never guess beyond it):"]
    for task in tasks[:8]:
        since = _aware(task.updated_at)
        days = (moment - since).days
        age = "today" if days == 0 else f"{days} day(s) ago"
        status = "closed" if task.closed_at else f"waiting on {task.waiting_on}"
        detail = ", ".join(
            f"{key}={value}"
            for key, value in (task.detail or {}).items()
            if value not in (None, "", [])
        )
        lines.append(
            f"- ref={task.external_ref} kind={task.kind} state={task.state} ({status}, "
            f"last change {since.date().isoformat()}, {age}) {task.title}"
            + (f" [{detail}]" if detail else "")
            + (f' note="{task.status_message}"' if task.status_message else "")
        )
    return "\n".join(lines)
