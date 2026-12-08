import { formatHttpFallback, resolveApiErrorMessage } from "@/lib/errors";

export interface TraceItem {
  name: string;
  kind: "mcp_tool" | "event" | "refused";
  detail: string;
  status?: "ok" | "error";
}

export interface TrainView {
  train_no: string;
  name: string;
  station: string;
  depart_time: string;
  status: string;
  delay_minutes: number;
  platform?: string | null;
  run_id?: string | null;
}

export interface ParkView {
  park: string;
  block_id: string;
  block_name: string;
  session: string;
  gate_time: string;
}

export interface RideChange {
  at: string;
  source: string;
  message: string;
}

export interface Ride {
  ride_id: string;
  status: "scheduled" | "rescheduled" | "cancelled";
  kind: "station" | "safari";
  ride_date: string;
  pickup: string;
  pickup_at: string | null;
  drop_off: string;
  fare_lkr: number;
  riders: number;
  reply: string;
  note: string | null;
  train: TrainView | null;
  park: ParkView | null;
  changes: RideChange[];
  trace: TraceItem[];
  booked_by: string | null;
  created_at: string;
}

export interface GovernmentEvent {
  id: string | null;
  received_at: string;
  type: string;
  service: string | null;
  action: string | null;
  target: string | null;
  reason: string | null;
  rides_updated: string[];
}

export interface UberAccess {
  client_id: string;
  scopes: string[];
  partners: string[];
  watching_events: boolean;
}

export interface BookingAttempt {
  tool: string;
  refused: boolean;
  code: string;
  message: string;
  ride: Ride;
}

export interface DemoLogin {
  access_token: string;
  subject: string;
  name: string;
}

export interface AgentHealth {
  status: string;
  service: string;
  watching_events: boolean;
}

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export const RIDE_AGENT_URL = (
  import.meta.env.NEXT_PUBLIC_RIDE_AGENT_URL ?? "http://localhost:8200"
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
  let response: Response;
  try {
    response = await fetch(`${RIDE_AGENT_URL}${path}`, {
      method: options.method ?? (options.body !== undefined ? "POST" : "GET"),
      headers,
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
    });
  } catch {
    throw new ApiError(0, formatHttpFallback(0));
  }
  const text = await response.text();
  const payload = parseJsonBody(text);
  if (!response.ok) {
    throw new ApiError(response.status, resolveApiErrorMessage(payload, text, response.status));
  }
  return (payload ?? {}) as T;
}

export function demoLogin(): Promise<DemoLogin> {
  return apiCall<DemoLogin>("/api/rides/demo-login", null, { body: {} });
}

export function requestRide(token: string, message: string): Promise<Ride> {
  return apiCall<Ride>("/api/rides", token, { body: { message } });
}

export function fetchRide(token: string, rideId: string): Promise<Ride> {
  return apiCall<Ride>(`/api/rides/${encodeURIComponent(rideId)}`, token);
}

export function refreshRide(token: string, rideId: string): Promise<Ride> {
  return apiCall<Ride>(`/api/rides/${encodeURIComponent(rideId)}/refresh`, token, { body: {} });
}

export function fetchAgentHealth(): Promise<AgentHealth> {
  return apiCall<AgentHealth>("/healthz", null);
}

export function tryBooking(token: string, rideId: string): Promise<BookingAttempt> {
  return apiCall<BookingAttempt>(`/api/rides/${encodeURIComponent(rideId)}/try-booking`, token, {
    body: {},
  });
}

export function listRides(token: string): Promise<Ride[]> {
  return apiCall<Ride[]>("/api/rides", token);
}

export function fetchFeed(token: string): Promise<GovernmentEvent[]> {
  return apiCall<GovernmentEvent[]>("/api/rides/feed", token);
}

export function fetchAccess(token: string): Promise<UberAccess> {
  return apiCall<UberAccess>("/api/rides/access", token);
}
