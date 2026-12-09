from types import SimpleNamespace
from typing import Any

from cg_common.config import get_settings
from cg_common.ids import user_ref
from cg_portal import citizen_ai
from cg_portal.citizen_ai.requests import GROUP_PERMIT, open_request
from google.genai import types

from tests.system import Gateway

NIC = "903450342V"


async def test_each_turn_rebuilds_its_session_from_stored_messages(
    monkeypatch: Any, gateway: Gateway
) -> None:
    """No conversation lives in process memory: any copy of the portal can take the next
    turn, and a government update stored between turns is part of the next turn's context."""
    from cg_portal.citizen_ai import runtime as runtime_mod

    settings = get_settings()
    monkeypatch.setattr(settings, "citizen_model_provider", "gemini")
    monkeypatch.setattr(settings, "google_api_key", "dummy-key")
    monkeypatch.setattr(settings, "citizen_recent_message_window", 20)

    seen: list[list[str]] = []
    services: list[Any] = []

    class RecordingRunner:
        def __init__(self, *, session_service: Any, **_kwargs: Any) -> None:
            self.sessions = session_service
            services.append(session_service)

        async def run_async(self, *, user_id: str, session_id: str, **_kwargs: Any) -> Any:
            session = await self.sessions.get_session(
                app_name=runtime_mod.APP_NAME, user_id=user_id, session_id=session_id
            )
            seen.append([event.content.parts[0].text for event in session.events])
            yield SimpleNamespace(
                author="citizen_coordinator",
                content=types.Content(role="model", parts=[types.Part(text=f"reply {len(seen)}")]),
                is_final_response=lambda: True,
            )

    monkeypatch.setattr(runtime_mod, "Runner", RecordingRunner)

    _reply, session_id, _trace, _pending = await citizen_ai.citizen_turn(
        NIC, "Is Yala open on Saturday?", "en", None
    )
    await open_request(
        owner_ref=user_ref(NIC),
        kind=GROUP_PERMIT,
        external_ref="task_demo",
        title="Group safari: 3 jeep(s) at yala-b1 on 2026-12-20",
        detail={"date": "2026-12-20", "jeeps": 3},
        state="working",
        session_id=session_id,
    )
    await citizen_ai.handle_a2a_async_update(
        user_ref(NIC),
        "task_demo",
        "group_permit_request",
        "case_demo",
        "completed",
        "The warden approved your group safari.",
    )
    await citizen_ai.citizen_turn(NIC, "Any news on my group safari?", "en", session_id)

    assert services[0] is not services[1]
    assert seen[0] == []
    assert seen[1][0] == "Is Yala open on Saturday?"
    assert seen[1][1] == "reply 1"
    assert any("group safari on 2026-12-20 is approved" in text for text in seen[1])
