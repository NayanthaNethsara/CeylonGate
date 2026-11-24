from typing import Any, Literal

from pydantic import BaseModel, Field


class ProtocolTraceStep(BaseModel):
    name: str
    kind: Literal["a2a", "mcp_resource", "mcp_tool"]
    detail: str = ""


class AgentTurnResult(BaseModel):
    reply: str
    tool_trace: list[ProtocolTraceStep] = Field(default_factory=list)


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
            detail = ", ".join(f"{key}={val}" for key, val in list(args.items())[:3])
            steps.append(ProtocolTraceStep(name=call_name, kind="mcp_tool", detail=detail))
    return steps
