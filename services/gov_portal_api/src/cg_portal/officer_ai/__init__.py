"""The officer field assistant: an ADK agent graph that answers a warden's or railway
supervisor's questions from live data and keeps their field-update draft. It never publishes;
the officer's Confirm does."""

from cg_portal.officer_ai.runtime import officer_turn

__all__ = ["officer_turn"]
