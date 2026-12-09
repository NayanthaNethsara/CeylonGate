from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from cg_common.errors import CGError
from cg_common.ids import new_id, user_ref
from cg_common.sealing import seal, unseal
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from cg_portal.citizen_ai.privacy.vault import PiiVault
from cg_portal.db import get_database
from cg_portal.models import (
    CitizenMemory,
    CitizenMessage,
    CitizenPendingAction,
    CitizenSession,
    CitizenTask,
    utcnow,
)
from cg_portal.policies import read_value

MAX_TRIP_FACTS = 10


@asynccontextmanager
async def _db_scope(db: AsyncSession | None) -> AsyncIterator[tuple[AsyncSession, bool]]:
    if db is not None:
        yield db, False
        return
    async with get_database().session() as session:
        yield session, True


@dataclass
class PendingBooking:
    id: str
    tool: str
    args: dict[str, Any]
    summary: str


def _ensure_aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


async def _chat_lifetime(db: AsyncSession) -> timedelta:
    """A chat can be continued, and is kept, this long after its last use (policy
    `retention.chat_days`); the retention job deletes it after that."""
    return timedelta(days=float(await read_value(db, "retention.chat_days")))


async def get_or_create_session(
    nic: str, language: str, session_id: str | None
) -> tuple[CitizenSession, PiiVault]:
    """Load an active DB session (if valid and owned by the citizen) or create a fresh one."""
    owner_ref = user_ref(nic)
    now = utcnow()
    async with get_database().session() as db:
        ttl = await _chat_lifetime(db)
        if session_id:
            row = await db.get(CitizenSession, session_id)
            if (
                row is not None
                and row.user_ref == owner_ref
                and _ensure_aware(row.expires_at) > now
            ):
                row.last_seen_at = now
                row.expires_at = now + ttl
                row.language = language
                await db.commit()
                return row, PiiVault.from_sealed(nic, row.sealed_vault)

        vault = PiiVault(self_nic=nic)
        row = CitizenSession(
            id=new_id("cses"),
            user_ref=owner_ref,
            language=language,
            sealed_vault=vault.seal_to_str(),
            summary="",
            summarized_up_to_id=0,
            created_at=now,
            last_seen_at=now,
            expires_at=now + ttl,
        )
        db.add(row)
        await db.commit()
        return row, vault


async def chat_for_background(
    owner_ref: str, language: str, title: str, *, db: AsyncSession | None = None
) -> str:
    """The chat a background update goes to: the citizen's latest, or a new one titled for it.

    A new chat starts with an empty vault, since the citizen's NIC is only known when they are
    signed in; the vault is sealed without it."""
    async with _db_scope(db) as (session, should_commit):
        latest = await session.scalar(
            select(CitizenSession)
            .where(CitizenSession.user_ref == owner_ref)
            .order_by(CitizenSession.last_seen_at.desc())
            .limit(1)
        )
        now = utcnow()
        if latest is not None and _ensure_aware(latest.expires_at) > now:
            return latest.id
        row = CitizenSession(
            id=new_id("cses"),
            user_ref=owner_ref,
            language=language,
            sealed_vault=PiiVault(self_nic="").seal_to_str(),
            summary=title,
            summarized_up_to_id=0,
            created_at=now,
            last_seen_at=now,
            expires_at=now + await _chat_lifetime(session),
        )
        session.add(row)
        if should_commit:
            await session.commit()
        else:
            await session.flush()
        return row.id


async def save_session_state(
    session_id: str,
    vault: PiiVault,
    language: str,
    summary: str | None = None,
    summarized_up_to_id: int | None = None,
) -> None:
    """Persist encrypted vault and optional rolling summary onto the session row."""
    now = utcnow()
    async with get_database().session() as db:
        row = await db.get(CitizenSession, session_id)
        if row is None:
            return
        ttl = await _chat_lifetime(db)
        row.sealed_vault = vault.seal_to_str()
        row.language = language
        row.last_seen_at = now
        row.expires_at = now + ttl
        if summary is not None:
            row.summary = summary
        if summarized_up_to_id is not None:
            row.summarized_up_to_id = summarized_up_to_id
        await db.commit()


async def append_message(
    session_id: str,
    role: str,
    content: str,
    tool_trace: list[dict[str, str]] | None = None,
) -> CitizenMessage:
    """Persist a single PII-redacted message to conversation history."""
    async with get_database().session() as db:
        msg = CitizenMessage(
            session_id=session_id,
            role=role,
            content=content,
            tool_trace=list(tool_trace or []),
        )
        db.add(msg)
        await db.commit()
        await db.refresh(msg)
        return msg


async def load_messages(
    session_id: str, limit: int = 100, *, db: AsyncSession | None = None
) -> list[CitizenMessage]:
    """Load a session's latest messages, oldest first."""
    async with _db_scope(db) as (session, _):
        rows = await session.scalars(
            select(CitizenMessage)
            .where(CitizenMessage.session_id == session_id)
            .order_by(CitizenMessage.id.desc())
            .limit(limit)
        )
        return list(reversed(list(rows)))


async def create_pending_action(
    session_id: str, nic: str, tool: str, args: dict[str, Any], summary: str
) -> PendingBooking:
    """Persist a sealed confirmation proposal in the portal database."""
    return await create_pending_for(user_ref(nic), session_id, tool, args, summary)


async def create_pending_for(
    owner_ref: str,
    session_id: str,
    tool: str,
    args: dict[str, Any],
    summary: str,
    *,
    db: AsyncSession | None = None,
) -> PendingBooking:
    """A proposal for a citizen who is not in the chat: the background agent prepares it, and
    only the citizen's own Confirm runs it."""
    action_id = new_id("pbk")
    async with _db_scope(db) as (session, should_commit):
        row = CitizenPendingAction(
            id=action_id,
            session_id=session_id,
            user_ref=owner_ref,
            tool=tool,
            sealed_args=seal(args),
            summary=summary,
            status="pending",
        )
        session.add(row)
        if should_commit:
            await session.commit()
        else:
            await session.flush()
    return PendingBooking(id=action_id, tool=tool, args=args, summary=summary)


async def list_pending_actions(session_id: str, nic: str) -> list[PendingBooking]:
    """List still-pending proposals for a citizen session."""
    owner_ref = user_ref(nic)
    async with get_database().session() as db:
        rows = await db.scalars(
            select(CitizenPendingAction)
            .where(
                CitizenPendingAction.session_id == session_id,
                CitizenPendingAction.user_ref == owner_ref,
                CitizenPendingAction.status == "pending",
            )
            .order_by(CitizenPendingAction.created_at.asc())
        )
        return [
            PendingBooking(
                id=row.id,
                tool=row.tool,
                args=unseal(row.sealed_args),
                summary=row.summary,
            )
            for row in rows
        ]


async def pop_pending_action(
    nic: str, session_id: str, booking_id: str, new_status: str
) -> tuple[CitizenPendingAction, dict[str, Any]]:
    """Atomically claim and resolve a pending action owned by the signed-in citizen."""
    owner_ref = user_ref(nic)
    async with get_database().session() as db:
        session_row = await db.get(CitizenSession, session_id)
        if session_row is None or session_row.user_ref != owner_ref:
            raise CGError("NOT_FOUND", "This conversation has ended. Please ask again.")
        row = await db.get(CitizenPendingAction, booking_id, with_for_update=True)
        if (
            row is None
            or row.session_id != session_id
            or row.user_ref != owner_ref
            or row.status != "pending"
        ):
            raise CGError("NOT_FOUND", "This booking is no longer waiting for you")
        args = unseal(row.sealed_args)
        row.status = new_status
        row.resolved_at = utcnow()
        await db.commit()
        return row, args


async def get_session_view(nic: str, session_id: str) -> dict[str, Any]:
    """Return redacted conversation history and active pending actions for UI restore."""
    owner_ref = user_ref(nic)
    async with get_database().session() as db:
        session_row = await db.get(CitizenSession, session_id)
        if session_row is None or session_row.user_ref != owner_ref:
            raise CGError("NOT_FOUND", "Session not found")
        messages = await db.scalars(
            select(CitizenMessage)
            .where(CitizenMessage.session_id == session_id)
            .order_by(CitizenMessage.id.asc())
        )
        pending_rows = await db.scalars(
            select(CitizenPendingAction)
            .where(
                CitizenPendingAction.session_id == session_id,
                CitizenPendingAction.user_ref == owner_ref,
                CitizenPendingAction.status == "pending",
            )
            .order_by(CitizenPendingAction.created_at.asc())
        )
        return {
            "session_id": session_row.id,
            "language": session_row.language,
            "summary": session_row.summary,
            "messages": [
                {
                    "id": msg.id,
                    "role": msg.role,
                    "content": msg.content,
                    "tool_trace": msg.tool_trace,
                    "created_at": msg.created_at,
                }
                for msg in messages
            ],
            "pending": [
                {"id": item.id, "tool": item.tool, "summary": item.summary} for item in pending_rows
            ],
        }


def _session_title(first_prompt: str | None, summary: str) -> str:
    candidate = (first_prompt or summary or "").strip()
    if not candidate:
        return "New conversation"
    single_line = " ".join(candidate.split())
    return single_line if len(single_line) <= 64 else f"{single_line[:61].rstrip()}..."


async def list_sessions(nic: str, limit: int = 25) -> list[dict[str, Any]]:
    """List recent active sessions for a citizen, titled by first user prompt or summary."""
    owner_ref = user_ref(nic)
    now = utcnow()
    async with get_database().session() as db:
        rows = list(
            await db.scalars(
                select(CitizenSession)
                .where(CitizenSession.user_ref == owner_ref)
                .order_by(CitizenSession.last_seen_at.desc())
                .limit(limit)
            )
        )
        active = [row for row in rows if _ensure_aware(row.expires_at) > now]
        if not active:
            return []

        session_ids = [row.id for row in active]
        msgs = await db.scalars(
            select(CitizenMessage)
            .where(
                CitizenMessage.session_id.in_(session_ids),
                CitizenMessage.role == "user",
            )
            .order_by(CitizenMessage.id.asc())
        )
        first_prompt_by_session: dict[str, str] = {}
        for msg in msgs:
            if msg.session_id not in first_prompt_by_session:
                first_prompt_by_session[msg.session_id] = msg.content

        return [
            {
                "session_id": row.id,
                "title": _session_title(first_prompt_by_session.get(row.id), row.summary),
                "language": row.language,
                "last_seen_at": row.last_seen_at,
                "created_at": row.created_at,
            }
            for row in active
        ]


async def delete_session(nic: str, session_id: str) -> None:
    """Delete a citizen-owned session and its messages and pending actions."""
    owner_ref = user_ref(nic)
    async with get_database().session() as db:
        session_row = await db.get(CitizenSession, session_id)
        if session_row is None or session_row.user_ref != owner_ref:
            raise CGError("NOT_FOUND", "Session not found")
        for msg in await db.scalars(
            select(CitizenMessage).where(CitizenMessage.session_id == session_id)
        ):
            await db.delete(msg)
        for pending in await db.scalars(
            select(CitizenPendingAction).where(CitizenPendingAction.session_id == session_id)
        ):
            await db.delete(pending)
        await db.delete(session_row)
        await db.commit()


async def latest_session_for_user(owner_ref: str) -> CitizenSession | None:
    """Find the most recently active non-expired session for a citizen user_ref."""
    now = utcnow()
    async with get_database().session() as db:
        rows = await db.scalars(
            select(CitizenSession)
            .where(CitizenSession.user_ref == owner_ref)
            .order_by(CitizenSession.last_seen_at.desc())
            .limit(5)
        )
        for row in rows:
            if _ensure_aware(row.expires_at) > now:
                return row
    return None


async def get_or_create_memory(
    owner_ref: str, preferred_language: str = "en", *, db: AsyncSession | None = None
) -> CitizenMemory:
    """Load or create scoped cross-session shared memory for a citizen user_ref."""
    async with _db_scope(db) as (session, should_commit):
        memory = await session.get(CitizenMemory, owner_ref)
        if memory is None:
            memory = CitizenMemory(
                user_ref=owner_ref,
                preferred_language=preferred_language,
                companion_aliases=[],
                trip_facts=[],
            )
            session.add(memory)
            if should_commit:
                await session.commit()
                await session.refresh(memory)
            else:
                await session.flush()
        return memory


async def upsert_memory_companions(
    owner_ref: str, companion_aliases: list[dict[str, str]], preferred_language: str | None = None
) -> None:
    """Update safe companion aliases and language preference in shared memory."""
    async with get_database().session() as db:
        memory = await db.get(CitizenMemory, owner_ref)
        if memory is None:
            memory = CitizenMemory(user_ref=owner_ref)
            db.add(memory)
        memory.companion_aliases = list(companion_aliases)
        if preferred_language:
            memory.preferred_language = preferred_language
        memory.updated_at = utcnow()
        await db.commit()


async def update_memory_language(owner_ref: str, preferred_language: str) -> None:
    """Update the citizen's preferred language in shared memory without altering companions."""
    async with get_database().session() as db:
        memory = await db.get(CitizenMemory, owner_ref)
        if memory is None:
            memory = CitizenMemory(user_ref=owner_ref, preferred_language=preferred_language)
            db.add(memory)
        else:
            memory.preferred_language = preferred_language
        memory.updated_at = utcnow()
        await db.commit()


async def record_trip_fact(owner_ref: str, fact: dict[str, Any]) -> None:
    """Append a concise, PII-free confirmed trip fact to shared memory."""
    async with get_database().session() as db:
        memory = await db.get(CitizenMemory, owner_ref)
        if memory is None:
            memory = CitizenMemory(user_ref=owner_ref)
            db.add(memory)
        facts = list(memory.trip_facts or [])
        facts.insert(0, {**fact, "recorded_at": utcnow().isoformat()})
        memory.trip_facts = facts[:MAX_TRIP_FACTS]
        memory.updated_at = utcnow()
        await db.commit()


async def forget_citizen(owner_ref: str) -> None:
    """Delete what the assistant keeps about a citizen: every chat, saved companions, trip facts,
    and closed requests. Open requests stay, so a reply from an officer still reaches them, but
    they no longer point at a chat."""
    async with get_database().session() as db:
        sessions = select(CitizenSession.id).where(CitizenSession.user_ref == owner_ref)
        await db.execute(delete(CitizenMessage).where(CitizenMessage.session_id.in_(sessions)))
        await db.execute(
            delete(CitizenPendingAction).where(CitizenPendingAction.user_ref == owner_ref)
        )
        await db.execute(delete(CitizenSession).where(CitizenSession.user_ref == owner_ref))
        await db.execute(delete(CitizenMemory).where(CitizenMemory.user_ref == owner_ref))
        await db.execute(
            delete(CitizenTask).where(
                CitizenTask.user_ref == owner_ref, CitizenTask.closed_at.is_not(None)
            )
        )
        await db.execute(
            update(CitizenTask)
            .where(CitizenTask.user_ref == owner_ref)
            .values(origin_session_id=None)
        )
        await db.commit()
