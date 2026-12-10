import logging
from dataclasses import dataclass, field
from typing import Any

import httpx
from cg_common.errors import CGError
from cg_common.ids import user_ref

from cg_portal.access import citizen
from cg_portal.citizen_ai.persistence import store
from cg_portal.citizen_ai.persistence.store import PendingBooking
from cg_portal.citizen_ai.privacy.vault import PiiVault
from cg_portal.clients import gateway

logger = logging.getLogger(__name__)

A2A_STATE_LABELS = {
    "TASK_STATE_SUBMITTED": "submitted",
    "TASK_STATE_WORKING": "working",
    "TASK_STATE_INPUT_REQUIRED": "input-required",
    "TASK_STATE_COMPLETED": "completed",
    "TASK_STATE_REJECTED": "rejected",
    "TASK_STATE_FAILED": "failed",
}


async def call_gateway_mcp_tool(
    nic: str, tool: str, args: dict[str, Any], *, assisted_by: str | None = None
) -> dict[str, Any]:
    return await gateway(
        "POST",
        f"/internal/citizen/tools/{tool}",
        actor=citizen(nic, assisted_by=assisted_by),
        json={"args": args},
    )


async def call_citizen_a2a(
    nic: str, rpc: dict[str, Any], *, assisted_by: str | None = None
) -> dict[str, Any]:
    return await gateway(
        "POST",
        "/internal/citizen/a2a",
        actor=citizen(nic, assisted_by=assisted_by),
        json={"rpc": rpc},
    )


def parse_a2a_task(rpc: dict[str, Any]) -> dict[str, Any]:
    if "error" in rpc and isinstance(rpc["error"], dict):
        return {
            "error": "A2A_ERROR",
            "message": str(rpc["error"].get("message", "Government agent request failed")),
        }
    result = rpc.get("result")
    task = result.get("task", result) if isinstance(result, dict) else None
    if not isinstance(task, dict):
        return {"error": "A2A_ERROR", "message": "Unexpected response from government agent"}
    status = task.get("status") or {}
    parts = (status.get("message") or {}).get("parts") or []
    message = next((str(part["text"]) for part in parts if "text" in part), "")
    input_request = next(
        (part["data"] for part in parts if isinstance(part.get("data"), dict)), None
    )
    outcome = None
    artifacts = task.get("artifacts") or []
    if artifacts:
        art_parts = artifacts[-1].get("parts") or []
        outcome = next(
            (part["data"] for part in art_parts if isinstance(part.get("data"), dict)), None
        )
    raw_state = str(status.get("state", ""))
    return {
        "task_id": task.get("id"),
        "context_id": task.get("contextId"),
        "state": A2A_STATE_LABELS.get(raw_state, raw_state.lower() or "working"),
        "message": message,
        "input_request": input_request,
        "outcome": outcome,
    }


@dataclass
class ToolContext:
    """Shared execution context injected into all specialist tool closures."""

    nic: str
    session_id: str
    language: str
    vault: PiiVault
    assisted_by: str | None = None
    trace: list[dict[str, str]] = field(default_factory=list)
    pending: list[PendingBooking] = field(default_factory=list)
    # What each look-up returned this turn, so the verifier can check the reply's figures
    # against the data rather than trust the model.
    results: list[tuple[str, Any]] = field(default_factory=list)
    tool_calls_count: int = 0

    @property
    def owner_ref(self) -> str:
        return user_ref(self.nic)

    async def call_mcp(self, tool: str, args: dict[str, Any]) -> dict[str, Any]:
        self.trace.append({"name": tool, "kind": "mcp_tool"})
        try:
            result = await call_gateway_mcp_tool(self.nic, tool, args, assisted_by=self.assisted_by)
            self.results.append((tool, result))
            return result
        except CGError as error:
            self.trace[-1]["status"] = "error"
            return {"error": error.code, "message": error.message}
        except (httpx.HTTPError, RuntimeError) as error:
            logger.warning("Citizen MCP tool %s failed: %s", tool, error)
            self.trace[-1]["status"] = "error"
            return {
                "error": "SERVICE_UNAVAILABLE",
                "message": "Service temporarily unavailable. Please try again.",
            }

    async def call_internal(
        self, name: str, method: str, path: str, *, kind: str = "mcp_resource", **kwargs: Any
    ) -> dict[str, Any] | list[Any]:
        self.trace.append({"name": name, "kind": kind})
        try:
            result = await gateway(
                method, path, actor=citizen(self.nic, assisted_by=self.assisted_by), **kwargs
            )
            self.results.append((name, result))
            return result
        except CGError as error:
            self.trace[-1]["status"] = "error"
            return {"error": error.code, "message": error.message}
        except (httpx.HTTPError, RuntimeError) as error:
            logger.warning("Citizen internal call %s failed: %s", name, error)
            self.trace[-1]["status"] = "error"
            return {
                "error": "SERVICE_UNAVAILABLE",
                "message": "Service temporarily unavailable. Please try again.",
            }

    async def call_a2a(self, trace_name: str, rpc: dict[str, Any]) -> dict[str, Any]:
        self.trace.append({"name": trace_name, "kind": "a2a"})
        try:
            result = parse_a2a_task(
                await call_citizen_a2a(self.nic, rpc, assisted_by=self.assisted_by)
            )
            self.results.append((trace_name, result))
            return result
        except CGError as error:
            self.trace[-1]["status"] = "error"
            return {"error": error.code, "message": error.message}
        except (httpx.HTTPError, RuntimeError) as error:
            logger.warning("Citizen A2A call %s failed: %s", trace_name, error)
            self.trace[-1]["status"] = "error"
            return {
                "error": "SERVICE_UNAVAILABLE",
                "message": "Service temporarily unavailable. Please try again.",
            }

    async def propose(self, tool: str, args: dict[str, Any], summary: str) -> dict[str, Any]:
        safe_summary = self.vault.redact_text(summary)
        booking = await store.create_pending_action(
            self.session_id, self.nic, tool, args, safe_summary
        )
        self.pending.append(booking)
        self.trace.append({"name": tool, "kind": "proposal"})
        return {"status": "waiting_for_citizen", "summary": safe_summary}
