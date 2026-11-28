import json
from typing import Any

from cg_common.config import get_settings
from cg_common.errors import CGError
from fastapi import APIRouter, Request

from cg_hotel import rooms
from cg_hotel.signing import verify_detached_signature

router = APIRouter(tags=["a2a"])


@router.get("/.well-known/agent-card.json")
async def agent_card() -> dict[str, Any]:
    base = get_settings().public_hotel_agent_url.rstrip("/")
    return {
        "name": "Cinnamon Life Concierge (demo)",
        "description": (
            "Hotel partner concierge answering structured government verification queries."
        ),
        "version": "1.0.0",
        "url": f"{base}/a2a",
        "capabilities": {"streaming": False, "pushNotifications": False},
        "securitySchemes": {"governmentSignature": {"type": "http", "scheme": "X-CG-Signature"}},
        "skills": [
            {
                "id": "answer_government_query",
                "name": "Answer government query",
                "description": (
                    "Answers structured proof of accommodation queries from hotel booking records."
                ),
                "tags": ["hospitality", "accommodation"],
            }
        ],
    }


@router.post("/a2a")
async def handle_a2a(request: Request) -> dict[str, Any]:
    body = await request.body()
    await verify_detached_signature(body, request.headers.get("x-cg-signature"))
    try:
        rpc = json.loads(body.decode())
    except ValueError as exc:
        raise CGError("VALIDATION_ERROR", "A2A body must be JSON") from exc

    rpc_id = rpc.get("id")
    method = rpc.get("method")
    if method not in ("SendMessage", "message/send"):
        raise CGError("VALIDATION_ERROR", f"Unsupported method {method}")

    message = rpc.get("params", {}).get("message", {})
    booking_ref = None
    for part in message.get("parts", []):
        if isinstance(part.get("data"), dict):
            booking_ref = part["data"].get("booking_ref")
    answer = rooms.find_booking_for_query(str(booking_ref) if booking_ref else None)
    return {
        "jsonrpc": "2.0",
        "id": rpc_id,
        "result": {
            "role": "ROLE_AGENT",
            "parts": [{"data": answer}],
        },
    }
