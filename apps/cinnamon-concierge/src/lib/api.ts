export interface ProtocolTraceItem {
  name: string;
  kind: "a2a" | "mcp_resource" | "mcp_tool";
  detail: string;
  status?: "ok" | "error";
}

export interface ServiceHealth {
  status: string;
  service: string;
  llm_provider?: string;
  llm_model?: string;
}

export interface ConciergeReply {
  reply: string;
  session_id: string;
  user_id: string;
  tool_trace?: ProtocolTraceItem[];
}

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

const AGENT_B2B_URL = (
  import.meta.env.NEXT_PUBLIC_AGENT_B2B_URL ?? "http://localhost:8002"
).replace(/\/+$/, "");

function parseJsonBody(text: string): unknown {
  if (!text) {
    return null;
  }
  try {
    return JSON.parse(text) as unknown;
  } catch {
    return null;
  }
}

function resolveErrorDetail(payload: unknown, text: string, status: number): string {
  if (payload && typeof payload === "object" && "detail" in payload) {
    const detail = (payload as { detail?: unknown }).detail;
    if (typeof detail === "string" && detail) {
      return detail;
    }
  }
  const trimmed = text.trim();
  if (trimmed && !trimmed.startsWith("<") && trimmed.length <= 240) {
    return trimmed;
  }
  return `HTTP ${status}`;
}

export async function sendConciergeMessage(
  token: string | null,
  message: string,
  sessionId?: string,
  userId = "guest-demo",
): Promise<ConciergeReply> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const response = await fetch(`${AGENT_B2B_URL}/api/concierge/chat`, {
    method: "POST",
    headers,
    body: JSON.stringify({
      message,
      session_id: sessionId,
      user_id: userId,
    }),
  });
  const text = await response.text();
  const payload = parseJsonBody(text);
  if (!response.ok) {
    throw new ApiError(response.status, resolveErrorDetail(payload, text, response.status));
  }
  return (payload ?? {}) as ConciergeReply;
}

export async function fetchConciergeHealth(): Promise<ServiceHealth> {
  const response = await fetch(`${AGENT_B2B_URL}/health`);
  const text = await response.text();
  const payload = parseJsonBody(text);
  if (!response.ok) {
    throw new ApiError(response.status, resolveErrorDetail(payload, text, response.status));
  }
  return (payload ?? {}) as ServiceHealth;
}
