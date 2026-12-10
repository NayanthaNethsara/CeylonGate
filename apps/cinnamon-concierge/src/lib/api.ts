import { formatHttpFallback, resolveApiErrorMessage } from "@/lib/errors";

export interface ProtocolTraceItem {
  name: string;
  kind: "a2a" | "mcp_resource" | "mcp_tool" | "fleet" | "event" | "agent" | "workflow";
  detail: string;
  status?: "ok" | "error";
}

export interface ServiceHealth {
  status: string;
  service: string;
  watching_events?: boolean;
}

export type Source = "hotel" | "railways" | "wildlife" | "immigration" | "fleet";
export type Stage = "gather" | "proposed" | "awaiting_consent" | "booking" | "booked";

export interface PlanItem {
  source: Source;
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
  name?: string | null;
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
  source: "hotel" | "railways" | "wildlife" | "fleet";
  reference: string;
  summary: string;
  /** What CeylonGate told us since booking (closure, refund decision), or a planned ride. */
  status?:
    "booked" | "planned" | "disrupted" | "refund_requested" | "refund_approved" | "refund_rejected";
  notice?: string | null;
}

export interface Leg {
  leg_id: string;
  source: Source;
  time: string | null;
  title: string;
  detail: string;
  /** proposed, held, needs_consent, booked, planned, scheduled, rescheduled, later, submitted… */
  status: string;
  note?: string | null;
  price_lkr: number;
  reference?: string | null;
  ride_id?: string | null;
}

export interface TripDay {
  day: number;
  date: string | null;
  title: string;
  sleep?: string | null;
  legs: Leg[];
}

export interface TripBrief {
  arrival_date: string | null;
  departure_date: string | null;
  days: number | null;
  pax: number | null;
  interests: string[];
  pace: string;
  travel_class: string;
  trains: boolean;
  include_eta: boolean;
}

export interface Estimate {
  hotel_lkr: number;
  fleet_lkr: number;
  government_lkr: number;
  total_lkr: number;
}

export interface TripMessage {
  role: "guest" | "concierge";
  text: string;
  kind: "reply" | "update";
  source?: string | null;
  tone?: "info" | "success" | "warning";
  at: number;
}

export interface AgentJob {
  job_id: string;
  kind: "booking" | "government" | "fleet";
  label: string;
  state: "running" | "waiting" | "done" | "failed" | "interrupted";
  detail?: string | null;
  steps: string[];
  started_at: number;
  updated_at: number;
}

export interface TripStateResponse {
  session_id: string;
  stage: Stage;
  title: string;
  reply: string;
  suggestions: string[];
  brief: TripBrief;
  itinerary: TripDay[];
  plan: PlanItem[];
  estimate: Estimate | null;
  consent?: ConsentRequestSummary | null;
  bookings: BookingRecord[];
  tasks: TaskStatus[];
  tool_trace?: ProtocolTraceItem[];
  messages: TripMessage[];
  jobs: AgentJob[];
}

export interface TripSummary {
  session_id: string;
  title: string;
  stage: Stage;
  updated_at: number;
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
  import.meta.env.NEXT_PUBLIC_HOTEL_AGENT_URL ?? "http://localhost:8100"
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
    response = await fetch(`${HOTEL_AGENT_URL}${path}`, {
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

export interface DemoGuest {
  name: string;
  email: string;
  passcode_required: boolean;
}

export interface DemoSession {
  access_token: string;
  expires_in: number;
  subject: string;
  name: string;
}

export function fetchDemoGuest(): Promise<DemoGuest> {
  return apiCall<DemoGuest>("/api/concierge/demo-login", null);
}

export function startDemoSession(passcode: string): Promise<DemoSession> {
  return apiCall<DemoSession>("/api/concierge/demo-login", null, { body: { passcode } });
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

export function holdConciergeTrip(
  token: string | null,
  sessionId: string,
): Promise<TripStateResponse> {
  return apiCall<TripStateResponse>(
    `/api/concierge/sessions/${encodeURIComponent(sessionId)}/hold`,
    token,
    { body: {} },
  );
}

export function fetchTrip(token: string | null, sessionId: string): Promise<TripStateResponse> {
  return apiCall<TripStateResponse>(
    `/api/concierge/sessions/${encodeURIComponent(sessionId)}`,
    token,
  );
}

export function listTrips(token: string | null): Promise<TripSummary[]> {
  return apiCall<TripSummary[]>("/api/concierge/sessions", token);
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

export function requestClosureRefund(
  token: string | null,
  sessionId: string,
  reference: string,
): Promise<TripStateResponse> {
  return apiCall<TripStateResponse>(
    `/api/concierge/sessions/${encodeURIComponent(sessionId)}/bookings/${encodeURIComponent(reference)}/refund`,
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

export type RideStatus = "planned" | "scheduled" | "rescheduled" | "cancelled";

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
  status: RideStatus;
  kind: string;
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
  trace: ProtocolTraceItem[];
  booked_by: string | null;
  created_at: string;
  title?: string | null;
  trip_id?: string | null;
  dispatch_at?: string | null;
  driver?: string | null;
  vehicle?: string | null;
  plate?: string | null;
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

export function listFleetRides(token: string | null): Promise<Ride[]> {
  return apiCall<Ride[]>("/api/fleet/rides", token);
}

export function requestFleetRide(token: string | null, message: string): Promise<Ride> {
  return apiCall<Ride>("/api/fleet/rides", token, { body: { message } });
}

export function fetchFleetRide(token: string | null, rideId: string): Promise<Ride> {
  return apiCall<Ride>(`/api/fleet/rides/${encodeURIComponent(rideId)}`, token);
}

export function refreshFleetRide(token: string | null, rideId: string): Promise<Ride> {
  return apiCall<Ride>(`/api/fleet/rides/${encodeURIComponent(rideId)}/refresh`, token, {
    body: {},
  });
}

export function fetchFleetFeed(token: string | null): Promise<GovernmentEvent[]> {
  return apiCall<GovernmentEvent[]>("/api/fleet/feed", token);
}
