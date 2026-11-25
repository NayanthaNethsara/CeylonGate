from typing import Any, Literal

from pydantic import BaseModel, Field

_SENSITIVE_ARG_KEYS = frozenset(
    {"passport_number", "passenger_id", "visitor_id", "nic", "token", "secret", "password"}
)
_ERROR_MARKERS = (
    "isError: True",
    "isError=True",
    "Missing required scopes",
    "Anti-scalping rate limit",
    "is CLOSED",
)


class ProtocolTraceStep(BaseModel):
    name: str
    kind: Literal["a2a", "mcp_resource", "mcp_tool"]
    detail: str = ""
    status: Literal["ok", "error"] = "ok"


class AgentTurnResult(BaseModel):
    reply: str
    tool_trace: list[ProtocolTraceStep] = Field(default_factory=list)


def _mask_sensitive_value(value: Any) -> str:
    text = str(value).strip()
    if len(text) >= 5:
        return f"***{text[-4:]}"
    return "[redacted]"


def _is_error_marker_object(value: Any) -> bool:
    if getattr(value, "isError", False) is True or getattr(value, "is_error", False) is True:
        return True
    if isinstance(value, str):
        stripped = value.strip()
        return stripped.startswith("Error") or any(marker in value for marker in _ERROR_MARKERS)
    if isinstance(value, dict):
        if (
            value.get("isError") is True
            or value.get("is_error") is True
            or bool(value.get("error"))
        ):
            return True
        if str(value.get("status", "")).upper() == "DENIED":
            return True
    return False


def _is_error_response(response: Any) -> bool:
    if _is_error_marker_object(response):
        return True
    if isinstance(response, dict):
        result = response.get("result")
        if result is not None:
            if _is_error_marker_object(result):
                return True
            result_text = str(result)
            if result_text.strip().startswith("Error") or any(
                marker in result_text for marker in _ERROR_MARKERS
            ):
                return True
    return False


def extract_trace_steps_from_event(event: Any) -> list[ProtocolTraceStep]:
    content = getattr(event, "content", None)
    parts = getattr(content, "parts", None) or []
    steps: list[ProtocolTraceStep] = []
    for part in parts:
        function_call = getattr(part, "function_call", None)
        if function_call is None:
            continue
        call_name = str(getattr(function_call, "name", "") or "").strip()
        if not call_name:
            continue
        raw_args = getattr(function_call, "args", None)
        args = raw_args if isinstance(raw_args, dict) else {}
        if call_name == "transfer_to_agent":
            target = str(args.get("agent_name") or "remote_a2a")
            steps.append(ProtocolTraceStep(name=target, kind="a2a", detail="A2A delegation"))
        elif call_name == "load_mcp_resource":
            names = args.get("resource_names")
            joined = (
                ", ".join(str(item) for item in names)
                if isinstance(names, list) and names
                else "mcp_resource"
            )
            steps.append(ProtocolTraceStep(name=joined, kind="mcp_resource", detail="MCP resource"))
        else:
            formatted_args = []
            for key, val in list(args.items())[:3]:
                display_val = (
                    _mask_sensitive_value(val) if str(key).lower() in _SENSITIVE_ARG_KEYS else val
                )
                formatted_args.append(f"{key}={display_val}")
            steps.append(
                ProtocolTraceStep(
                    name=call_name,
                    kind="mcp_tool",
                    detail=", ".join(formatted_args),
                )
            )
    return steps


def apply_trace_responses_from_event(event: Any, steps: list[ProtocolTraceStep]) -> None:
    content = getattr(event, "content", None)
    parts = getattr(content, "parts", None) or []
    for part in parts:
        function_response = getattr(part, "function_response", None)
        if function_response is None:
            continue
        resp_name = str(getattr(function_response, "name", "") or "").strip()
        if not resp_name:
            continue
        response = getattr(function_response, "response", None)
        if not _is_error_response(response):
            continue
        for step in reversed(steps):
            if step.status != "ok":
                continue
            is_match = (
                step.kind == "mcp_resource"
                if resp_name == "load_mcp_resource"
                else step.name == resp_name
            )
            if is_match:
                step.status = "error"
                break
