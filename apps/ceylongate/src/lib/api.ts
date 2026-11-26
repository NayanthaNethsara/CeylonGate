export interface ParkBlock {
  park_name: string;
  block_code: string;
  status: string;
  reason: string | null;
  reopens_at: string | null;
  updated_by: string;
  updated_at: string;
}

export interface TrainSchedule {
  train_code: string;
  train_name: string;
  origin: string;
  destination: string;
  departure_time: string;
  arrival_time: string;
  available_seats: number;
  fare_lkr: number;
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

export interface IssuedPermit {
  permit_number: string;
  block_code: string;
  visit_date: string;
  visitor_name: string;
  visitor_id_hash: string;
  visitor_count: number;
  subject_id: string;
  actor_agent_id: string | null;
  created_at: string;
}

export interface IssuedTrainBooking {
  pnr: string;
  train_code: string;
  travel_date: string;
  passenger_name: string;
  passenger_id_hash: string;
  seat_count: number;
  total_fare_lkr: number;
  subject_id: string;
  actor_agent_id: string | null;
  created_at: string;
}

export interface IssuedRecordsResponse {
  permits: IssuedPermit[];
  train_bookings: IssuedTrainBooking[];
}

export interface GovernanceMetrics {
  total_calls: number;
  allowed_calls: number;
  denied_calls: number;
  commercial_calls: number;
  free_calls: number;
  total_revenue_lkr: number;
}

export interface ProtocolTraceItem {
  name: string;
  kind: "a2a" | "mcp_resource" | "mcp_tool";
  detail: string;
  status?: "ok" | "error";
}

export interface AgentReply {
  reply: string;
  session_id: string;
  actor: {
    subject: string;
    actor_agent_id: string | null;
    actor_type: string;
  };
  tool_trace?: ProtocolTraceItem[];
}

export interface ServiceHealth {
  status: string;
  service: string;
  llm_provider?: string;
  llm_model?: string;
}

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export const GATEWAY_URL = (
  import.meta.env.NEXT_PUBLIC_GOV_MCP_GATEWAY_URL ?? "http://localhost:8000"
).replace(/\/+$/, "");
export const AGENTS_GOV_URL = (
  import.meta.env.NEXT_PUBLIC_AGENTS_GOV_URL ?? "http://localhost:8001"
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

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init);
  const text = await response.text();
  const payload = parseJsonBody(text);
  if (!response.ok) {
    throw new ApiError(response.status, resolveErrorDetail(payload, text, response.status));
  }
  return (payload ?? {}) as T;
}

export function fetchServiceHealth(baseUrl: string): Promise<ServiceHealth> {
  return requestJson<ServiceHealth>(`${baseUrl}/health`);
}

export function fetchYalaBlocks(): Promise<ParkBlock[]> {
  return requestJson<ParkBlock[]>(`${GATEWAY_URL}/api/parks/yala`);
}

export function fetchTrains(): Promise<TrainSchedule[]> {
  return requestJson<TrainSchedule[]>(`${GATEWAY_URL}/api/trains`);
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

export function fetchIssuedRecords(token: string, limit = 25): Promise<IssuedRecordsResponse> {
  return requestJson<IssuedRecordsResponse>(`${GATEWAY_URL}/api/records/bookings?limit=${limit}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
}
