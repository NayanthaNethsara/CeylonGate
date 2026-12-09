from typing import Any

from cg_portal.citizen_ai.persistence import store
from cg_portal.citizen_ai.tools.context import ToolContext

PLAIN_LOG_ACTIONS = {
    "railways.book_seats": "Railways booked train seats for you",
    "railways.cancel_booking": "Railways cancelled a train booking",
    "railways.rebook_booking": "Railways rebooked your train seats",
    "wildlife.book_permit": "Wildlife issued your safari permit",
    "wildlife.cancel_permit": "Wildlife cancelled a permit",
    "wildlife.reschedule_permit": "Wildlife rescheduled your safari permit",
    "wildlife.group_permit_request": "Sent a group safari request to the wildlife warden",
    "a2a.reply": "Replied to a government officer request",
    "a2a.get_task": "Checked status of a government officer request",
    "consent.granted": "You allowed a business to act for you",
    "consent.withdrawn": "You withdrew a business's permission",
    "consent.denied": "You declined a business's request",
}


def build_account_tools(ctx: ToolContext) -> list[Any]:
    """Create citizen profile, companion, alert, consent, and audit tools."""

    async def get_my_profile() -> dict[str, Any]:
        """Get the signed-in citizen's name, companion aliases, and unread alerts."""
        profile = await ctx.call_internal("citizen.profile", "GET", "/internal/citizen/profile")
        if isinstance(profile, dict) and "error" in profile:
            return profile
        assert isinstance(profile, dict)
        safe_companions = ctx.vault.register_companions(profile.get("companions", []))
        preferred_lang = str(profile.get("preferred_language", "si"))
        await store.upsert_memory_companions(ctx.owner_ref, safe_companions, preferred_lang)
        alerts = await ctx.call_internal("citizen.alerts", "GET", "/internal/citizen/alerts")
        return {
            "name": profile.get("name", ""),
            "preferred_language": preferred_lang,
            "companions": safe_companions,
            "alerts": alerts if isinstance(alerts, list) else [],
        }

    async def add_companion(name: str, nic_token: str, relation: str) -> dict[str, Any]:
        """Save a family companion using the tokenized <PII:NIC_...> token."""
        resolved_nic = ctx.vault.resolve_nic(nic_token)
        if not resolved_nic:
            return {
                "error": "VALIDATION_ERROR",
                "message": "Provide a valid tokenized NIC reference for the companion.",
            }
        if not name.strip() or not relation.strip():
            return {
                "error": "VALIDATION_ERROR",
                "message": "Both companion name and relation are required.",
            }
        result = await ctx.call_internal(
            "citizen.add_companion",
            "POST",
            "/internal/citizen/companions",
            json={
                "name": name.strip(),
                "nic_no": resolved_nic,
                "relation": relation.strip(),
            },
        )
        if isinstance(result, dict) and "error" in result:
            return result
        assert isinstance(result, dict)
        safe_companions = ctx.vault.register_companions(result.get("companions", []))
        await store.upsert_memory_companions(ctx.owner_ref, safe_companions)
        return {"status": "saved", "companions": safe_companions}

    async def acknowledge_alert(alert_id: str) -> dict[str, Any]:
        """Mark a citizen alert as acknowledged after informing the citizen."""
        if not alert_id.strip():
            return {"error": "VALIDATION_ERROR", "message": "alert_id is required"}
        result = await ctx.call_internal(
            "citizen.ack_alert",
            "POST",
            f"/internal/citizen/alerts/{alert_id.strip()}/ack",
        )
        return result if isinstance(result, dict) else {"result": result}

    async def list_my_bookings() -> dict[str, Any]:
        """List the citizen's existing train and safari bookings."""
        rows = await ctx.call_internal(
            "citizen.bookings", "GET", "/internal/bookings", params={"user_ref": ctx.owner_ref}
        )
        if isinstance(rows, dict) and "error" in rows:
            return rows
        return {"bookings": rows if isinstance(rows, list) else []}

    async def list_my_consents() -> dict[str, Any]:
        """List third-party businesses that currently hold or held permission on your account."""
        rows = await ctx.call_internal(
            "citizen.consents", "GET", "/internal/consents", params={"user_ref": ctx.owner_ref}
        )
        if isinstance(rows, dict) and "error" in rows:
            return rows
        return {"consents": rows if isinstance(rows, list) else []}

    async def withdraw_consent(consent_id: str, summary: str) -> dict[str, Any]:
        """Prepare withdrawing a third-party business's data consent for the citizen to confirm."""
        if ctx.assisted_by:
            return {
                "error": "FORBIDDEN",
                "message": "Consent changes must be made by the citizen directly.",
            }
        if not consent_id.strip():
            return {"error": "VALIDATION_ERROR", "message": "consent_id is required."}
        return await ctx.propose("consent.withdraw", {"consent_id": consent_id.strip()}, summary)

    async def view_data_log(limit: int = 20) -> dict[str, Any]:
        """Show a plain-language log of actions and data access performed for the citizen."""
        rows = await ctx.call_internal(
            "citizen.data_log",
            "GET",
            "/internal/audit",
            params={"on_behalf_of": ctx.owner_ref, "limit": min(max(1, limit), 50)},
        )
        if isinstance(rows, dict) and "error" in rows:
            return rows
        entries = rows if isinstance(rows, list) else []
        return {
            "entries": [
                {
                    "ts": row.get("ts"),
                    "what": PLAIN_LOG_ACTIONS.get(str(row.get("action", "")), row.get("action")),
                    "outcome": "done" if row.get("outcome") == "allowed" else "refused",
                }
                for row in entries
            ]
        }

    return [
        get_my_profile,
        add_companion,
        acknowledge_alert,
        list_my_bookings,
        list_my_consents,
        withdraw_consent,
        view_data_log,
    ]
