from cg_portal.citizen_ai.persistence import store
from cg_portal.citizen_ai.privacy.vault import PiiVault
from cg_portal.models import CitizenMemory, CitizenMessage, CitizenSession

MAX_SUMMARY_CHARS = 1200


def _compact_line(msg: CitizenMessage, vault: PiiVault) -> str:
    clean = vault.redact_text(msg.content).replace("\n", " ").strip()
    if len(clean) > 160:
        clean = f"{clean[:157]}..."
    return f"- {msg.role}: {clean}"


async def compact_session_context(
    session: CitizenSession, vault: PiiVault, recent_window: int
) -> tuple[str, list[CitizenMessage]]:
    """Summarize older messages into a rolling PII-redacted summary and keep recent messages."""
    messages = await store.load_messages(session.id)
    if len(messages) <= recent_window:
        return session.summary or "", messages

    older = messages[:-recent_window]
    recent = messages[-recent_window:]
    unsummarized = [msg for msg in older if msg.id > session.summarized_up_to_id]
    summary = session.summary or ""
    if unsummarized:
        new_lines = [_compact_line(msg, vault) for msg in unsummarized]
        combined = "\n".join(part for part in (summary, *new_lines) if part)
        if len(combined) > MAX_SUMMARY_CHARS:
            combined = f"...\n{combined[-(MAX_SUMMARY_CHARS - 4) :]}"
        last_id = unsummarized[-1].id
        await store.save_session_state(
            session.id,
            vault,
            session.language,
            summary=combined,
            summarized_up_to_id=last_id,
        )
        summary = combined
    return summary, recent


def format_shared_memory(memory: CitizenMemory) -> str:
    """Format scoped cross-session shared memory (companions, trip facts). Requests come from
    `citizen_ai.requests`."""
    lines: list[str] = []
    if memory.companion_aliases:
        comp_str = ", ".join(
            f"{item.get('alias')}: {item.get('name')} ({item.get('relation')})"
            for item in memory.companion_aliases
        )
        lines.append(f"Saved companions: {comp_str}")
    if memory.trip_facts:
        fact_parts = [
            str(item.get("summary", "")) for item in memory.trip_facts[:5] if item.get("summary")
        ]
        if fact_parts:
            lines.append("Recent confirmed activity: " + " | ".join(fact_parts))
    return "\n".join(lines)
