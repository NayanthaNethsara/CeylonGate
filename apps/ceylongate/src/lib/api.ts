export interface ParkBlock {
  park_name: string;
  block_code: string;
  status: string;
  reason: string | null;
  reopens_at: string | null;
  updated_by: string;
  updated_at: string;
}

export interface AuditLogEntry {
  id: number;
  timestamp: string;
  subject: string;
  actor_agent_id: string | null;
  actor_type: string;
  client_id: string | null;
  action: string;
  resource: string;
  scope_used: string;
  fee_lkr: number;
  status: string;
  detail: string | null;
}

export interface GovernanceMetrics {
  total_calls: number;
  allowed_calls: number;
  denied_calls: number;
  commercial_calls: number;
  free_calls: number;
  total_revenue_lkr: number;
}

export interface AgentReply {
  reply: string;
  session_id: string;
  actor: {
    subject: string;
    actor_agent_id: string | null;
    actor_type: string;
  };
}

const GATEWAY_URL = (
  process.env.NEXT_PUBLIC_GOV_MCP_GATEWAY_URL ?? "http://localhost:8000"
).replace(/\/+$/, "");
const AGENTS_GOV_URL = (process.env.NEXT_PUBLIC_AGENTS_GOV_URL ?? "http://localhost:8001").replace(
  /\/+$/,
  "",
);

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init);
  const text = await response.text();
  const payload = text ? (JSON.parse(text) as Record<string, unknown>) : {};
  if (!response.ok) {
    const detail = typeof payload.detail === "string" ? payload.detail : `HTTP ${response.status}`;
    throw new Error(detail);
  }
  return payload as T;
}

export function fetchYalaBlocks(): Promise<ParkBlock[]> {
  return requestJson<ParkBlock[]>(`${GATEWAY_URL}/api/parks/yala`);
}

export function publishOfficerUpdate(
  token: string,
  message: string,
  sessionId?: string,
): Promise<AgentReply> {
  return requestJson<AgentReply>(`${AGENTS_GOV_URL}/api/officer/publish`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ message, session_id: sessionId }),
  });
}

export function sendCitizenAssist(
  token: string,
  payload: {
    message: string;
    session_id?: string;
    image_base64?: string;
    image_mime_type?: string;
  },
): Promise<AgentReply> {
  return requestJson<AgentReply>(`${AGENTS_GOV_URL}/api/citizen/assist`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  });
}

export function fetchAuditLogs(token: string, limit = 50): Promise<AuditLogEntry[]> {
  return requestJson<AuditLogEntry[]>(`${GATEWAY_URL}/api/audit?limit=${limit}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
}

export function fetchGovernanceMetrics(token: string): Promise<GovernanceMetrics> {
  return requestJson<GovernanceMetrics>(`${GATEWAY_URL}/api/metrics`, {
    headers: { Authorization: `Bearer ${token}` },
  });
}
