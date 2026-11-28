from pathlib import Path
from typing import Any

from cg_common.config import get_settings
from cg_common.models import get_model
from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from cg_portal.clients import gateway

APP_NAME = "ceylongate-citizen"
INSTRUCTION = (Path(__file__).parent / "prompts" / "citizen.md").read_text()
_sessions = InMemorySessionService()


def _tools(nic: str, trace: list[dict[str, str]]) -> list[Any]:
    async def call(tool: str, args: dict[str, Any]) -> dict[str, Any]:
        trace.append({"name": tool, "kind": "mcp_tool"})
        try:
            return await gateway(
                "POST", f"/internal/citizen/tools/{tool}", json={"nic": nic, "args": args}
            )
        except Exception as error:
            trace[-1]["status"] = "error"
            return {"error": str(error)}

    async def search_trains(
        origin: str, destination: str, date: str, pax: int = 1
    ) -> dict[str, Any]:
        """Find trains with seats free for citizens. date is YYYY-MM-DD."""
        return await call(
            "railways.search_trains",
            {"origin": origin, "destination": destination, "date": date, "pax": pax},
        )

    async def get_park_status(date: str | None = None) -> dict[str, Any]:
        """Live Yala blocks: open or closed and why. date is YYYY-MM-DD or empty for today."""
        return await call("wildlife.get_park_status", {"park": "yala", "date": date})

    async def search_slots(date: str, block: str | None = None) -> dict[str, Any]:
        """Find Yala safari slots on a date. block is like yala-b5, or empty."""
        return await call("wildlife.search_slots", {"park": "yala", "date": date, "block": block})

    async def book_seats(run_id: str, people: int) -> dict[str, Any]:
        """Book seats on a train run for the citizen's group. Only after the citizen said yes."""
        travellers = [nic] + [f"{nic}-G{index}" for index in range(1, people)]
        return await call("railways.book_seats", {"run_id": run_id, "travellers": travellers})

    async def book_permit(slot_id: str, people: int) -> dict[str, Any]:
        """Book a Yala safari permit (one jeep). Only after the citizen said yes."""
        return await call("wildlife.book_permit", {"slot_id": slot_id, "pax": people})

    return [search_trains, get_park_status, search_slots, book_seats, book_permit]


async def citizen_turn(
    nic: str, message: str, language: str, session_id: str | None
) -> tuple[str, str, list[dict[str, str]]]:
    if get_settings().citizen_model_provider == "gemini" and not get_settings().google_api_key:
        return (
            "The assistant is not available right now. Please try again later.",
            session_id or "offline",
            [],
        )
    trace: list[dict[str, str]] = []
    agent = LlmAgent(
        name="citizen_assistant",
        model=get_model("CITIZEN"),
        instruction=f"{INSTRUCTION}\n\nlanguage: {language}",
        tools=_tools(nic, trace),
    )
    user_id = f"citizen:{nic}"
    session = None
    if session_id:
        session = await _sessions.get_session(
            app_name=APP_NAME, user_id=user_id, session_id=session_id
        )
    if session is None:
        session = await _sessions.create_session(app_name=APP_NAME, user_id=user_id)
    runner = Runner(agent=agent, app_name=APP_NAME, session_service=_sessions)
    reply = ""
    async for event in runner.run_async(
        user_id=user_id,
        session_id=session.id,
        new_message=types.Content(role="user", parts=[types.Part(text=message)]),
    ):
        if event.is_final_response() and event.content and event.content.parts:
            reply = "".join(part.text or "" for part in event.content.parts)
    return reply, session.id, trace
