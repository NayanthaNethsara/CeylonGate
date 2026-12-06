import { extractApiError, formatHttpFallback } from "@/lib/errors";

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

export const PORTAL_URL = (
  import.meta.env.NEXT_PUBLIC_GOV_PORTAL_API_URL ?? "http://localhost:8030"
).replace(/\/+$/, "");
export const GATEWAY_URL = (
  import.meta.env.NEXT_PUBLIC_GOV_MCP_GATEWAY_URL ?? "http://localhost:8000"
).replace(/\/+$/, "");

type Options = {
  method?: string;
  body?: unknown;
  token?: string | null;
  idToken?: string | null;
};

async function request<T>(base: string, path: string, options: Options = {}): Promise<T> {
  const headers: Record<string, string> = {};
  if (options.body !== undefined) headers["Content-Type"] = "application/json";
  if (options.token) headers.Authorization = `Bearer ${options.token}`;
  if (options.idToken) headers["X-CG-Id-Token"] = options.idToken;
  let response: Response;
  try {
    response = await fetch(`${base}${path}`, {
      method: options.method ?? (options.body !== undefined ? "POST" : "GET"),
      headers,
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
    });
  } catch {
    throw new ApiError(0, "UNREACHABLE", formatHttpFallback(0));
  }
  const text = await response.text();
  let payload: unknown = null;
  try {
    payload = text ? JSON.parse(text) : null;
  } catch {
    payload = null;
  }
  if (!response.ok) {
    const resolved = extractApiError(payload, text, response.status);
    throw new ApiError(response.status, resolved.code, resolved.message);
  }
  return payload as T;
}

export const portal = <T>(path: string, options?: Options) => request<T>(PORTAL_URL, path, options);
export const gatewayApi = <T>(path: string, options?: Options) =>
  request<T>(GATEWAY_URL, path, options);

export type StaffInfo = {
  id: string;
  name: string;
  email: string;
  role: string;
  role_label: string;
  department_id: string;
  department: string;
  office: string;
};

export type Me = {
  kind: "staff" | "citizen";
  staff: StaffInfo | null;
  nic: string | null;
  name: string | null;
  permissions: { permission: string; scope_rule: string; qualifier: string | null }[];
  tools: string[];
};

export type TaskItem = {
  id: string;
  type: string;
  title: string;
  detail: string;
  due_at: string | null;
  link: string;
};

export type TeamMember = { name: string; role: string; office: string };

export type HomeSummary = {
  team: TeamMember[];
  open_tasks: number;
  decided_by_policy_today: number;
  active_closures: number;
  bookings_today: number;
  notices: string[];
};

export type ParkBlock = {
  block_id: string;
  name: string;
  status: "open" | "closed";
  closed_from: string | null;
  closed_to: string | null;
  reason: string | null;
};

export type ParkSlot = {
  slot_id: string;
  block_id: string;
  block_name: string;
  block_status: "open" | "closed";
  date: string;
  session: string;
  capacity: number;
  citizen_quota: number;
  booked_partner: number;
  booked_citizen: number;
  available_partner: number;
  available_citizen: number;
};

export type ParsedChange = {
  service: "wildlife" | "railways";
  action:
    | "close_block"
    | "open_block"
    | "cancel_run"
    | "restore_run"
    | "delay_run"
    | "add_carriage"
    | "update_fare"
    | "generate_runs"
    | "no_change";
  target: string;
  from_date: string | null;
  to_date: string | null;
  delay_minutes?: number | null;
  seats?: number | null;
  travel_class?: string | null;
  fare_lkr?: number | null;
  days?: number | null;
  reason: string | null;
  interpretation: string;
};

export type StateChangeRecord = {
  id: string;
  raw_text: string;
  status: "draft" | "confirmed" | "cancelled";
  changes: ParsedChange[];
  effects: { target: string; total: number; partner: number; citizen: number }[];
  source: string;
  message: string | null;
  created_at: string;
  published_at: string | null;
};

export type CaseSummary = {
  id: string;
  a2a_task_id: string;
  skill: string;
  state: string;
  partner_id: string;
  partner_name: string;
  travellers: number;
  flagged: number;
  first_flag: string | null;
  recommendation: string | null;
  override: boolean | null;
  sla_due_at: string | null;
  sla_status?: "ok" | "due_soon" | "breached" | "none";
  created_at: string;
};

export type CaseDetail = {
  summary: CaseSummary;
  request: Record<string, unknown>;
  brief: {
    summary?: string;
    recommendation?: string;
    reasoning?: string;
    confidence?: string;
    suggested_start_time?: string;
    suggested_question?: string | null;
    flags?: { rule_id: string; finding: string; why_it_matters: string }[];
    evidence_checked?: string[];
  };
  decision: string | null;
  decided_by: string | null;
  decision_note: string | null;
  override: boolean | null;
  officer_question: string | null;
  trace_id: string | null;
  timeline: {
    ts: string;
    from_state: string | null;
    to_state: string;
    actor: string;
    note: string;
  }[];
  travellers: {
    token: string;
    label: string;
    flags: { rule_id: string; severity: string; evidence: string }[];
    decision: string | null;
    eta_no: string | null;
    record: {
      name: string;
      nationality: string;
      passport: string;
      passport_valid_until: string;
      previous_records: { name: string; entry_date: string; compliant: boolean }[];
    };
  }[];
};

export type Suggestion = {
  id: string;
  target: string;
  evidence: {
    run_id: string;
    train: string;
    date: string;
    depart_time: string;
    class: string;
    load_factor: number;
    capacity: number;
    seats_for_citizens: number;
    seats_for_partners: number;
    carriage_seats: number;
  };
  ai_text: string;
  status: string;
  created_at: string;
};

export type TrainStatus = {
  train_no: string;
  name: string;
  origin: string;
  destination: string;
  depart_time: string;
  status: "running" | "cancelled";
  cancelled_dates: string[];
  cancel_reason: string | null;
};

export type TrainOption = {
  train_no: string;
  name: string;
  origin: string;
  destination: string;
  depart_time: string;
};

export type LoadPoint = {
  date: string;
  run_id: string;
  load_factor: number;
  available_partner: number;
  available_citizen: number;
  fare_lkr: number;
  capacity: number;
  carriages: number;
  booked_partner: number;
  booked_citizen: number;
  status?: string;
  delay_minutes?: number;
  platform?: string | null;
  cancel_reason?: string | null;
};

export type LoadForecast = {
  train_no: string;
  travel_class: string;
  threshold: number;
  spare_carriages: number;
  trains: TrainOption[];
  points: LoadPoint[];
};

export type RailwaysSummary = {
  active_trains: number;
  total_trains: number;
  runs_today: number;
  delayed_runs: number;
  cancelled_runs: number;
  bookings_total: number;
  bookings_checked_in: number;
  bookings_by_channel: Record<string, number>;
  fare_revenue_lkr: number;
};

export type SupervisorTrain = {
  train_no: string;
  name: string;
  origin: string;
  destination: string;
  stops: string[];
  depart_time: string;
  arrive_time: string;
  classes: string[];
  fares_lkr: Record<string, number>;
  active: boolean;
  status: "running" | "delayed" | "cancelled";
  cancelled_dates: string[];
  cancel_reason: string | null;
};

export type TrainCreateIn = {
  train_no: string;
  name: string;
  origin: string;
  destination: string;
  stops?: string[];
  depart_time: string;
  arrive_time: string;
  classes: string[];
  fares_lkr?: Record<string, number>;
};

export type TrainUpdateIn = {
  name?: string;
  origin?: string;
  destination?: string;
  stops?: string[];
  depart_time?: string;
  arrive_time?: string;
  fares_lkr?: Record<string, number>;
};

export type RailBookingRow = {
  pnr: string;
  run_id: string;
  train_no: string;
  train_name: string;
  origin: string;
  destination: string;
  date: string;
  travel_class: string;
  seats: number;
  coach: string;
  seat_numbers: string[];
  fare_lkr: number;
  channel: string;
  status: string;
  checked_in_at: string | null;
  created_at: string;
};

export type Application = {
  id: string;
  partner_name: string;
  requested_scopes: string[];
  contact: string;
  purpose: string;
  agent_card_url: string | null;
  ai_summary: {
    summary?: string;
    suggested_scopes?: string[];
    suggested_rate_limit?: number;
    risk_notes?: string[];
    source?: string;
  };
  status: string;
};

export type PartnerRow = {
  id: string;
  name: string;
  status: string;
  scopes: string[];
  rate_limit_per_min: number;
  calls_today: number;
  fees_month_lkr: number;
};

export type StaffRow = {
  id: string;
  name: string;
  email: string;
  department_id: string;
  office_id: string;
  office: string;
  role: string;
  role_label: string;
  mfa_enabled: boolean;
  status: string;
  last_active_at: string | null;
  invited_at: string;
};

export type RoleTable = {
  roles: { role: string; label: string; description: string }[];
  permissions: { role: string; permission: string; scope_rule: string; qualifier: string | null }[];
  departments: { id: string; name: string }[];
  offices: { id: string; department_id: string; name: string }[];
};

export type PolicyChange = {
  id: string;
  key: string;
  label: string;
  old_value: number;
  new_value: number;
  effective_from: string;
  reason: string;
  proposed_by: string;
  status: string;
  applied: boolean;
  decided_by: string | null;
};

export type Policies = {
  values: {
    key: string;
    label: string;
    unit: string;
    department: string;
    value: number;
    effective_from: string | null;
    scheduled: { change_id: string; value: number; effective_from: string }[];
  }[];
  changes: PolicyChange[];
  eta_rules: { rule_id: string; text: string }[];
};

export type ServiceEntry = {
  service_id: string;
  name: string;
  owner_department: string;
  exposure: string;
  scopes: string[];
  human_decision_rule: string;
  fee_note: string;
  enabled: boolean;
  disabled_reason: string | null;
};

export type AuditRow = {
  seq: number;
  ts: string;
  actor_type: string;
  actor_id: string;
  on_behalf_of: string | null;
  action: string;
  resource: string;
  outcome: string;
  details: Record<string, unknown>;
  trace_id: string | null;
};

export type AuditPipelineStep = {
  step: string;
  status: "passed" | "failed" | "skipped";
};

export type AuditTrace = {
  trace_id: string;
  pipeline_steps: AuditPipelineStep[];
  audit_entries: AuditRow[];
  meter_events: {
    id: string;
    partner_id: string | null;
    channel: string;
    service: string;
    action: string;
    fee_lkr: number;
    ref_id: string | null;
    created_at: string;
  }[];
  bookings: Booking[];
  webhook_deliveries: {
    id: string;
    partner_id: string;
    event_type: string;
    status: string;
    status_code: number | null;
    attempt: number;
    delivered_at: string;
  }[];
};

export type SignedAuditBundle = {
  bundle: {
    generated_at: string;
    count: number;
    chain_report: ChainReport;
    entries: (AuditRow & { id: string; prev_hash: string; row_hash: string })[];
  };
  signature: string;
  jwks_url: string;
};

export type AuditorMetrics = {
  revenue_lkr: number;
  partner_calls: number;
  citizen_requests: number;
  refused_calls: number;
  revenue_by_service: Record<string, number>;
  traffic_by_hour: { hour: number; partner: number; citizen: number }[];
  audit_entries: number;
  cases: {
    awaiting_officer: number;
    auto_approved_today: number;
    officer_decisions: number;
    overrides: number;
  };
};

export type ChainReport = {
  ok: boolean;
  entries: number;
  last_hash: string;
  first_broken_seq: number | null;
};

export type ConsentLogRow = {
  id: string;
  created_at: string;
  user_ref: string;
  partner_id: string;
  partner_name: string;
  purpose: string;
  items: string[];
  status: string;
};

export type Booking = {
  id: string;
  service: "railways" | "wildlife";
  sandbox_ref: string;
  target: string;
  service_date: string;
  partner_id: string | null;
  channel: string;
  units: number;
  status: string;
  created_at: string;
};

export type ProtocolTraceItem = {
  name: string;
  kind: "a2a" | "mcp_resource" | "mcp_tool" | "proposal";
  status?: "ok" | "error";
};

export type PendingBooking = { id: string; tool: string; summary: string };

export type CitizenReply = {
  reply: string;
  session_id: string;
  tool_trace: ProtocolTraceItem[];
  pending: PendingBooking[];
};

export type CitizenVoiceTranscript = {
  transcript: string;
  detected_language: "si" | "ta" | "en";
};

export type ConfirmedBooking = {
  status?: string;
  fee_lkr?: number;
  pnr?: string;
  permit_no?: string;
  task_id?: string;
  state?: string;
  message?: string;
  outcome?: { permit_nos?: string[]; start_time?: string } | null;
};

export type CitizenCompanion = {
  name: string;
  nic_no: string;
  relation: string;
};

export type CitizenAlert = {
  alert_id: string;
  nic_no: string;
  department: string;
  severity: "info" | "warning" | "urgent" | string;
  title: string;
  message: string;
  ref: string | null;
  acknowledged: boolean;
  created_at: string;
};

export type CitizenProfile = {
  nic: string;
  name: string;
  preferred_language: string;
  companions: CitizenCompanion[];
};

export type CitizenTrainRun = {
  run_id: string;
  train_no: string;
  name: string;
  origin: string;
  destination: string;
  stops: string[];
  date: string;
  depart_time: string;
  arrive_time: string;
  class: string;
  fare_lkr: number;
  status: string;
  delay_minutes: number;
  platform: string | null;
  cancel_reason: string | null;
  available_for_you: number;
  enough_for_party: boolean;
};

export type CitizenPark = {
  park_id: string;
  name: string;
  district: string;
  entry_fee_citizen_lkr: number;
  entry_fee_foreign_lkr: number;
  jeep_fee_lkr: number;
  highlights: string[];
};

export type CitizenSafariSlot = {
  slot_id: string;
  block_id: string;
  block_name: string;
  block_status: string;
  date: string;
  session: string;
  available_for_you: number;
};

export type CitizenGroupSafariRequest = {
  task_id: string;
  state: string;
  status_message: string;
  start_time: string | null;
  permit_nos: string[];
  created_at: string | null;
  completed_at: string | null;
};

export type CitizenManualBookResult = {
  ref: string;
  booking_id: string;
  pnr?: string;
  permit_no?: string;
  run_id?: string;
  slot_id?: string;
  seats?: number;
  coach?: string | null;
  seat_numbers?: string[];
  pax?: number;
  fare_lkr?: number;
  fee_lkr?: number;
  status: string;
};

export type CitizenSessionMessage = {
  id: number;
  role: "user" | "assistant" | "system";
  content: string;
  tool_trace: ProtocolTraceItem[];
  created_at: string;
};

export type CitizenSessionSummary = {
  session_id: string;
  title: string;
  language: "si" | "ta" | "en";
  last_seen_at: string;
  created_at: string;
};

export type CitizenSessionView = {
  session_id: string;
  language: "si" | "ta" | "en";
  summary: string;
  messages: CitizenSessionMessage[];
  pending: PendingBooking[];
};

export type CitizenNotification = {
  id: string;
  recipient_label: string;
  subject: string;
  body: string;
  event_type: string;
  ref_id: string | null;
  created_at: string;
};

export type DataLogEntry = { ts: string; action?: string; what: string; outcome: string };

export type PartnerMe = {
  partner_id: string;
  partner_name: string;
  status: string;
  scopes: string[];
  user_name: string;
  role: string;
};

export type PartnerUsage = {
  bookings: number;
  tasks_completed: number;
  tasks_open: number;
  fees_lkr: number;
};

export type BillingLine = {
  action: string;
  count: number;
  unit_fee_lkr: number;
  total_lkr: number;
};

export type PartnerTask = {
  task_id: string;
  skill: string;
  status: string;
  status_message: string | null;
  created_at: string;
  completed_at: string | null;
};

export type Credential = {
  id: string;
  name: string;
  client_id: string;
  environment: string;
  scopes: string[];
  ip_allowlist: string[];
  expires_at: string;
  last_used_at: string | null;
  revoked_at: string | null;
};

export type Webhook = {
  webhook_url: string | null;
  events: string[];
  agent_card_url: string | null;
  jwks_url: string;
};

export type ConsentView = {
  id: string;
  status: string;
  partner_name: string;
  partner_since: string | null;
  purpose: string;
  lifetime_minutes: number;
  items: { label: string; detail: string; owner: string }[];
  travellers: string[] | null;
  consent_id: string | null;
  expires_at: string | null;
};

export type PartnerServiceEntry = {
  service_id: string;
  name: string;
  exposure: string;
  scopes: string[];
  fee_note: string;
  enabled: boolean;
};

export type WebhookDelivery = {
  id: string;
  event_type: string;
  status_code: number | null;
  status: string;
  attempt: number;
  max_attempts: number;
  next_retry_at: string | null;
  last_error: string | null;
  delivered_at: string;
};

export type PartnerApplicationIn = {
  partner_name: string;
  contact: string;
  requested_scopes: string[];
  purpose: string;
  agent_card_url?: string;
};

export type PartnerApplicationOut = {
  id: string;
  status: string;
};
