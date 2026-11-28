export interface ProtocolTraceItem {
  name: string;
  kind: "a2a" | "mcp_resource" | "mcp_tool";
  detail: string;
  status?: "ok" | "error";
}

export interface ServiceHealth {
  status: string;
  service: string;
}

export interface PlanItem {
  source: "hotel" | "railways" | "wildlife" | "immigration";
  title: string;
  detail: string;
  adapted_note?: string | null;
}

export interface ConsentRequestSummary {
  request_id: string;
  consent_url: string;
  status: string;
  consent_id?: string | null;
}

export interface TravellerStatus {
  traveller: string;
  status: string;
  eta_no?: string | null;
  verified: boolean;
}

export interface TaskStatus {
  task_id: string;
  skill: string;
  state: string;
  status_message?: string | null;
  travellers: TravellerStatus[];
}

export interface BookingRecord {
  source: "hotel" | "railways" | "wildlife";
  reference: string;
  summary: string;
}

export interface TripStateResponse {
  session_id: string;
  reply: string;
  plan: PlanItem[];
  consent?: ConsentRequestSummary | null;
  bookings: BookingRecord[];
  tasks: TaskStatus[];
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

export const HOTEL_AGENT_URL = (
  import.meta.env.NEXT_PUBLIC_HOTEL_AGENT_URL ??
  import.meta.env.NEXT_PUBLIC_AGENT_B2B_URL ??
  "http://localhost:8100"
).replace(/\/+$/, "");

export const CEYLONGATE_WEB_URL = (
  import.meta.env.NEXT_PUBLIC_CEYLONGATE_WEB_URL ?? "http://localhost:3000"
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
  if (payload && typeof payload === "object") {
    if ("error" in payload) {
      const err = (payload as { error?: { message?: unknown } }).error;
      if (err && typeof err.message === "string" && err.message) {
        return err.message;
      }
    }
    if ("detail" in payload) {
      const detail = (payload as { detail?: unknown }).detail;
      if (typeof detail === "string" && detail) {
        return detail;
      }
    }
  }
  const trimmed = text.trim();
  if (trimmed && !trimmed.startsWith("<") && trimmed.length <= 240) {
    return trimmed;
  }
  return `HTTP ${status}`;
}

async function apiCall<T>(
  path: string,
  token: string | null,
  options: { method?: string; body?: unknown } = {},
): Promise<T> {
  const headers: Record<string, string> = {};
  if (options.body !== undefined) {
    headers["Content-Type"] = "application/json";
  }
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  const response = await fetch(`${HOTEL_AGENT_URL}${path}`, {
    method: options.method ?? (options.body !== undefined ? "POST" : "GET"),
    headers,
    body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
  });
  const text = await response.text();
  const payload = parseJsonBody(text);
  if (!response.ok) {
    throw new ApiError(response.status, resolveErrorDetail(payload, text, response.status));
  }
  return (payload ?? {}) as T;
}

export function sendConciergeMessage(
  token: string | null,
  message: string,
  sessionId?: string,
): Promise<TripStateResponse> {
  return apiCall<TripStateResponse>("/api/concierge/chat", token, {
    body: { message, session_id: sessionId },
  });
}

export function executeConciergeTrip(
  token: string | null,
  sessionId: string,
): Promise<TripStateResponse> {
  return apiCall<TripStateResponse>(
    `/api/concierge/sessions/${encodeURIComponent(sessionId)}/execute`,
    token,
    { body: {} },
  );
}

export function fetchSessionStatus(
  token: string | null,
  sessionId: string,
): Promise<TripStateResponse> {
  return apiCall<TripStateResponse>(
    `/api/concierge/sessions/${encodeURIComponent(sessionId)}/status`,
    token,
  );
}

export async function fetchConciergeHealth(): Promise<ServiceHealth> {
  return apiCall<ServiceHealth>("/healthz", null);
}
